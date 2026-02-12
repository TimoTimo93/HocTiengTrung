import json
import random
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

# Quiz engine v2:
# - Reads quiz_templates + quiz_template_configs.config_json
# - Supports scope=lesson, scope=unit_checkpoint
# - Mixes 20% SRS review items (vocabulary + grammar) when user_id is provided
# - Implements grammar_choice with fill-blank sentence (from grammar_point_examples)
#
# NOTE: Đây là engine "runtime" — không cần nhập tay câu hỏi.
# DB chỉ cần đủ: vocab + grammar_points + examples + micro_stories.

ZH_RE = re.compile(r"[\u4e00-\u9fff]+")

def _today_iso() -> str:
    return date.today().isoformat()

def _parse_iso(d: Optional[str]) -> Optional[date]:
    if not d:
        return None
    try:
        return date.fromisoformat(d[:10])
    except Exception:
        return None

def _uniq(seq):
    seen = set()
    out = []
    for x in seq:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out

def _shuffle_copy(xs):
    ys = list(xs)
    random.shuffle(ys)
    return ys

def _pick_unique(rows: List[Dict[str, Any]], n: int, key: str = "id") -> List[Dict[str, Any]]:
    if not rows:
        return []
    rows = _shuffle_copy(rows)
    out, seen = [], set()
    for r in rows:
        k = r.get(key)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
        if len(out) >= n:
            break
    return out

def _choose_distractors_vocab(conn, correct_vocab_id: int, correct_value: str, n: int,
                              strategy: str, hsk_level: Optional[int], hsk_band: Optional[str],
                              pool_values: Optional[List[str]] = None) -> List[str]:
    """
    strategy:
      - same_hsk_level
      - same_hsk_band
      - from_pool
    """
    vals: List[str] = []
    cur = conn.cursor()
    if pool_values:
        vals = [v for v in pool_values if v and v != correct_value]
    else:
        if strategy == "same_hsk_band" and hsk_band:
            cur.execute("""
                SELECT vietnamese_meaning AS v
                FROM vocabulary
                WHERE id != ? AND vietnamese_meaning IS NOT NULL AND length(vietnamese_meaning) > 0
                  AND hsk_band = ?
                ORDER BY RANDOM()
                LIMIT 80
            """, (correct_vocab_id, hsk_band))
            vals = [r["v"] for r in cur.fetchall()]
        elif strategy == "same_hsk_level" and hsk_level:
            cur.execute("""
                SELECT vietnamese_meaning AS v
                FROM vocabulary
                WHERE id != ? AND vietnamese_meaning IS NOT NULL AND length(vietnamese_meaning) > 0
                  AND hsk_level = ?
                ORDER BY RANDOM()
                LIMIT 80
            """, (correct_vocab_id, hsk_level))
            vals = [r["v"] for r in cur.fetchall()]
        else:
            cur.execute("""
                SELECT vietnamese_meaning AS v
                FROM vocabulary
                WHERE id != ? AND vietnamese_meaning IS NOT NULL AND length(vietnamese_meaning) > 0
                ORDER BY RANDOM()
                LIMIT 80
            """, (correct_vocab_id,))
            vals = [r["v"] for r in cur.fetchall()]
    vals = _uniq([v for v in vals if v and v != correct_value])
    random.shuffle(vals)
    return vals[:n]

def _choose_distractors_zh(conn, correct_text: str, n: int, strategy: str,
                           hsk_level: Optional[int], hsk_band: Optional[str]) -> List[str]:
    cur = conn.cursor()
    if strategy == "same_hsk_band" and hsk_band:
        cur.execute("""
            SELECT simplified AS s
            FROM vocabulary
            WHERE simplified IS NOT NULL AND length(simplified) > 0
              AND simplified != ?
              AND hsk_band = ?
            ORDER BY RANDOM()
            LIMIT 120
        """, (correct_text, hsk_band))
    elif strategy == "same_hsk_level" and hsk_level:
        cur.execute("""
            SELECT simplified AS s
            FROM vocabulary
            WHERE simplified IS NOT NULL AND length(simplified) > 0
              AND simplified != ?
              AND hsk_level = ?
            ORDER BY RANDOM()
            LIMIT 120
        """, (correct_text, hsk_level))
    else:
        cur.execute("""
            SELECT simplified AS s
            FROM vocabulary
            WHERE simplified IS NOT NULL AND length(simplified) > 0
              AND simplified != ?
            ORDER BY RANDOM()
            LIMIT 120
        """, (correct_text,))
    vals = _uniq([r["s"] for r in cur.fetchall() if r["s"]])
    random.shuffle(vals)
    return vals[:n]

def _split_zh_sentences(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"[。！？!\?；;\n]+", text)
    out: List[str] = []
    for p in parts:
        p = (p or "").strip()
        if 6 <= len(p) <= 80:
            out.append(p)
    return out


def _fetch_dialogue_texts(conn, hsk_level: Optional[int], limit: int = 60) -> List[Dict[str, Any]]:
    """Return dialogue snippets (as story-like dicts with chinese_text) when available.

    DB schema uses conversations + dialog_lines. We pull random lines at matching level,
    and also a few from nearby levels for variety.
    """
    cur = conn.cursor()
    out: List[Dict[str, Any]] = []
    try:
        if hsk_level:
            cur.execute("""
                SELECT dl.id AS line_id, dl.conversation_id, dl.chinese_text, c.hsk_level
                FROM dialog_lines dl
                JOIN conversations c ON c.id = dl.conversation_id
                WHERE dl.chinese_text IS NOT NULL AND length(dl.chinese_text) > 0
                  AND c.hsk_level = ?
                ORDER BY RANDOM()
                LIMIT ?
            """, (int(hsk_level), int(limit)))
        else:
            cur.execute("""
                SELECT dl.id AS line_id, dl.conversation_id, dl.chinese_text, c.hsk_level
                FROM dialog_lines dl
                JOIN conversations c ON c.id = dl.conversation_id
                WHERE dl.chinese_text IS NOT NULL AND length(dl.chinese_text) > 0
                ORDER BY RANDOM()
                LIMIT ?
            """, (int(limit),))
        for r in cur.fetchall():
            txt = (r["chinese_text"] or "").strip()
            if not txt:
                continue
            out.append({
                "id": f"dlg-{r['conversation_id']}-{r['line_id']}",
                "title_vi": None,
                "title_zh": None,
                "chinese_text": txt,
                "pinyin": None,
                "vietnamese_text": None,
                "audio_url": None,
                "_source": "dialog_line",
                "_conversation_id": r["conversation_id"],
                "_hsk_level": r["hsk_level"],
            })
    except Exception:
        return []
    return out


def _ensure_story_pool(
    conn,
    story_pool: Optional[List[Dict[str, Any]]],
    *,
    hsk_level: Optional[int],
    hsk_band: Optional[str],
    min_items: int = 8,
    extra_fetch: int = 60,
) -> List[Dict[str, Any]]:
    """Ensure we have enough natural-language text sources for sentence-based questions.

    story_pool can come from lesson_micro_stories; we extend it with:
      - micro_stories filtered by band (for HSK1–6)
      - dialogue lines filtered by hsk_level (when present)
    """
    pool: List[Dict[str, Any]] = list(story_pool or [])
    cur = conn.cursor()

    # Add micro-stories by band when pool is thin
    try:
        if len(pool) < min_items:
            if hsk_band and hsk_band in ("1","2","3","4","5","6"):
                cur.execute("""
                    SELECT id, title_vi, title_zh, chinese_text, pinyin, vietnamese_text, audio_url
                    FROM micro_stories
                    WHERE chinese_text IS NOT NULL AND length(chinese_text) > 0
                      AND hsk_min_band = ? AND hsk_max_band = ?
                    ORDER BY RANDOM()
                    LIMIT ?
                """, (hsk_band, hsk_band, int(extra_fetch)))
            else:
                cur.execute("""
                    SELECT id, title_vi, title_zh, chinese_text, pinyin, vietnamese_text, audio_url
                    FROM micro_stories
                    WHERE chinese_text IS NOT NULL AND length(chinese_text) > 0
                    ORDER BY RANDOM()
                    LIMIT ?
                """, (int(extra_fetch),))
            for r in cur.fetchall():
                pool.append(dict(r))
    except Exception:
        pass

    # Extend with dialogue lines when available
    try:
        pool.extend(_fetch_dialogue_texts(conn, hsk_level=hsk_level, limit=max(10, extra_fetch // 2)))
    except Exception:
        pass

    # Dedup
    seen = set()
    out: List[Dict[str, Any]] = []
    for it in pool:
        key = it.get("id") or (it.get("_source"), it.get("chinese_text"))
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out

def _markers_from_pattern(pattern: str) -> List[str]:
    p = (pattern or "").strip()
    if "因为" in p and ("所以" in p or "因此" in p):
        return ["因为", "所以"]
    if ("尽管" in p or "虽然" in p) and ("但是" in p or "可是" in p):
        return ["尽管" if "尽管" in p else "虽然", "但是" if "但是" in p else "可是"]
    if "连" in p and "都" in p:
        return ["连", "都"]
    if "何尝" in p and "不是" in p:
        return ["何尝不是"]
    if "把" in p:
        return ["把"]
    if "被" in p:
        return ["被"]
    if "不仅" in p and ("而且" in p or "还" in p):
        return ["不仅", "而且" if "而且" in p else "还"]
    tok = _extract_best_token_from_pattern(p)
    return [tok] if tok else []

def _story_id_sort_key(story: Dict[str, Any]) -> int:
    """Sort key for story items where id may be int-like or string-like."""
    v = story.get("id")
    try:
        return int(v)  # type: ignore[arg-type]
    except Exception:
        s = str(v or "")
        m = re.search(r"(\d+)$", s)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return 0
        return 0

def _pick_story_sentence(story_pool: Optional[List[Dict[str, Any]]], markers: List[str]) -> Optional[str]:
    if not story_pool or not markers:
        return None
    # newest stories first
    for story in sorted(story_pool, key=_story_id_sort_key, reverse=True):
        text = story.get("chinese_text") or ""
        for sent in _split_zh_sentences(text):
            ok = True
            for m in markers:
                if m == "何尝不是":
                    if "何尝" not in sent or "不是" not in sent:
                        ok = False; break
                else:
                    if m not in sent:
                        ok = False; break
            if ok:
                return sent
    return None

def _connector_options(correct: str, extra_pool: Optional[List[str]] = None) -> List[str]:
    pool = ["所以","因此","因为","但是","可是","不过","却","虽然","尽管","把","被","连","都","也","就","才","再","还","如果","要是","不仅","而且","是","有","在","了","吗","呢","不","很","给","跟","和","比","更","的","得","地","着","向","对","从","把","被"]
    if extra_pool:
        pool = list(extra_pool) + pool
    pool = _uniq([x for x in pool if x and x != correct])
    ([x for x in pool if x and x != correct])
    random.shuffle(pool)
    opts = [correct] + pool[:3]
    random.shuffle(opts)
    return opts

def _synthetic_fill_blank_for_markers(markers: List[str]) -> Optional[Tuple[str, str, List[str]]]:
    """Return (stem_zh, correct_token, distractors) for common marker patterns.

    Used only when we couldn't find a real sentence from stories/examples.
    Stem is designed to be *natural* and has exactly ONE blank.
    """
    if not markers:
        return None

    # because/so
    if markers == ["因为", "所以"]:
        return ("因为今天下雨，____我带了伞。", "所以", ["因为", "但是", "可是"])

    # although/but (虽然/但是, 尽管/但是)
    if markers[0] in ("虽然", "尽管") and len(markers) >= 2:
        return (f"{markers[0]}他很忙，____他还是来帮忙。", markers[1], ["所以", "因为", "而且"])

    # if/then
    if markers[0] in ("如果", "要是"):
        return ("____你有时间，就跟我一起去吧。", markers[0], ["因为", "虽然", "尽管"])

    # as long as
    if markers[0] == "只要":
        return ("____你努力学习，就一定能进步。", "只要", ["如果", "虽然", "因为"])

    # 把
    if markers == ["把"]:
        return ("我____书放在桌子上。", "把", ["被", "给", "向"])

    # 被
    if markers == ["被"]:
        return ("他的手机____别人拿走了。", "被", ["把", "给", "向"])

    # 连…都…
    if markers == ["连", "都"]:
        return ("他连这么简单的问题____不会。", "都", ["也", "才", "就"])

    # 何尝不是…
    if markers == ["何尝不是"] or "何尝不是" in markers:
        return ("这____不是一个好机会？", "何尝", ["当然", "已经", "只要"])

    # 不仅/而且
    if markers[0] == "不仅" and len(markers) >= 2:
        return ("他不仅会说中文，____会写汉字。", markers[1], ["但是", "所以", "因为"])

    # 一边…一边…
    if markers[0] == "一边" and len(markers) >= 2:
        return ("他____听音乐，一边学习。", "一边", ["虽然", "因为", "只要"])

    return None
def _try_story_fill_blank(grammar: Dict[str, Any], story_pool: Optional[List[Dict[str, Any]]]) -> Optional[Tuple[str, List[str], int]]:
    pattern = grammar.get("pattern") or ""
    markers = _markers_from_pattern(pattern)
    sent = _pick_story_sentence(story_pool, markers)
    if not sent:
        return None

    # Decide which token to blank (weighted variety but still pedagogical)
    blank_token: Optional[str] = None
    if markers == ["何尝不是"]:
        blank_token = "何尝"
    elif markers == ["因为", "所以"]:
        # mostly blank 所以; sometimes blank 因为 for variation
        blank_token = "所以" if "所以" in sent else "因为"
        if blank_token == "所以" and random.random() < 0.25 and "因为" in sent:
            blank_token = "因为"
        if blank_token == "因为" and "因为" not in sent:
            blank_token = "所以"
    elif markers and markers[0] in ("虽然", "尽管") and len(markers) >= 2:
        blank_token = markers[1] if random.random() < 0.7 else markers[0]
    elif markers == ["连", "都"]:
        blank_token = "都" if random.random() < 0.8 else "连"
    else:
        blank_token = markers[0] if markers else None

    if not blank_token or blank_token not in sent:
        return None

    stem = sent.replace(blank_token, "____", 1)

    # Distractors: prefer same grammar type (so options feel natural)
    gtype = _detect_grammar_type(pattern) if pattern else None
    dpool = _distractors_for_type(gtype, blank_token) if gtype else []
    options = [blank_token] + [d for d in dpool if d and d != blank_token]
    options = _uniq([o for o in options if o])

    # Fill remaining slots with connector pool
    while len(options) < 4:
        options.extend(_connector_options(blank_token, extra_pool=markers))
        options = _uniq([o for o in options if o])

    options = options[:4]
    random.shuffle(options)
    ans = options.index(blank_token)
    return (stem, options, ans)

def _extract_best_token_from_pattern(pattern: str) -> Optional[str]:
    if not pattern:
        return None
    tokens = ZH_RE.findall(pattern)
    if not tokens:
        return None
    # common placeholder tokens that are NOT good options in fill-blank MCQ
    stop = {
        "主语","宾语","动词","名词","形容词","副词","代词","介词","连词","助词","量词",
        "时间","地点","原因","结果","目的","条件","程度","比较","判断","事实","情况",
        "某人","某事","某物","某地","某个","任何人","任何事","A","B","C","X","Y","Z",
        "从句","小句","句子","结构","成分","对象"
    }
    # choose a token that is not a placeholder like 主语/动词/某人...
    cleaned = []
    for t in tokens:
        t = t.strip()
        if not t:
            continue
        if t in stop:
            continue
        # ignore extremely generic words that often appear as placeholders
        if len(t) >= 2 and t.endswith(("语", "词", "句")) and t in stop:
            continue
        cleaned.append(t)
    if not cleaned:
        # fallback: take the longest raw token
        cleaned = [t.strip() for t in tokens if t.strip()]
    cleaned = _uniq(cleaned)
    cleaned.sort(key=len, reverse=True)
    # prefer small-ish tokens (function words / connectors) for fill-blank
    for t in cleaned:
        if 1 <= len(t) <= 6:
            return t
    return cleaned[0] if cleaned else None

def _blank_out(sentence: str, token: str) -> Tuple[str, bool]:
    if not sentence or not token:
        return sentence, False
    if token in sentence:
        return sentence.replace(token, "___", 1), True
    return sentence, False



# --- Advanced grammar-choice helpers ---

GRAMMAR_TYPE_HINTS = [
    ("because_so", ["因为", "所以"]),
    ("although_but", ["虽然", "但是"]),
    ("despite_but", ["尽管", "但是"]),
    ("if_then", ["如果", "就"]),
    ("as_long_as", ["只要", "就"]),
    ("ba", ["把"]),
    ("bei", ["被"]),
    ("lian_dou", ["连", "都"]),
    ("hechang", ["何尝不是", "何尝"]),
]

GRAMMAR_TEMPLATES = {
    "because_so": {
        "blanks": {
            "因为": "___ 天气不好，所以我们改在室内。",
            "所以": "因为天气不好，___ 我们改在室内。",
        },
        "distractors": {
            "因为": ["如果", "虽然", "由于"],
            "所以": ["但是", "因此", "于是"],
        }
    },
    "although_but": {
        "blanks": {
            "虽然": "___ 他很忙，但是还是来帮忙了。",
            "但是": "虽然他很忙，___ 还是来帮忙了。",
        },
        "distractors": {
            "虽然": ["因为", "如果", "只要"],
            "但是": ["所以", "因此", "于是"],
        }
    },
    "despite_but": {
        "blanks": {
            "尽管": "___ 下雨了，我们还是出发吧。",
            "但是": "尽管下雨了，___ 我们还是出发吧。",
        },
        "distractors": {
            "尽管": ["虽然", "因为", "如果"],
            "但是": ["所以", "因此", "不过"],
        }
    },
    "if_then": {
        "blanks": {
            "如果": "___ 你有时间，就来参加吧。",
            "就": "如果你有时间，___ 来参加吧。",
        },
        "distractors": {
            "如果": ["因为", "虽然", "只要"],
            "就": ["才", "也", "都"],
        }
    },
    "as_long_as": {
        "blanks": {
            "只要": "___ 你努力学习，就会进步。",
            "就": "只要你努力学习，___ 会进步。",
        },
        "distractors": {
            "只要": ["如果", "因为", "虽然"],
            "就": ["才", "也", "都"],
        }
    },
    "ba": {
        "blanks": {
            "把": "他 ___ 书放在桌子上。",
        },
        "distractors": {
            "把": ["被", "给", "向"],
        }
    },
    "bei": {
        "blanks": {
            "被": "他 ___ 老师表扬了。",
        },
        "distractors": {
            "被": ["把", "让", "给"],
        }
    },
    "lian_dou": {
        "blanks": {
            "连": "他 ___ 这么简单的问题都不会。",
            "都": "他连这么简单的问题 ___ 不会。",
        },
        "distractors": {
            "连": ["就", "才", "还"],
            "都": ["也", "就", "才"],
        }
    },
    "hechang": {
        "blanks": {
            "何尝不是": "这 ___ 一种机会？",
            "何尝": "这 ___ 一种机会？",
        },
        "distractors": {
            "何尝不是": ["不是", "确实是", "怎么会"],
            "何尝": ["怎么", "为什么", "是否"],
        }
    }
}

def _detect_grammar_type(pattern: str) -> Optional[str]:
    p = (pattern or "").strip()
    if not p:
        return None
    for t, hints in GRAMMAR_TYPE_HINTS:
        if all(h in p for h in hints):
            return t
    # single-token types
    if "把" in p:
        return "ba"
    if "被" in p:
        return "bei"
    if "何尝不是" in p or "何尝" in p:
        return "hechang"
    return None

def _pick_blank_token_for_type(gtype: str) -> Optional[str]:
    tpl = GRAMMAR_TEMPLATES.get(gtype) or {}
    blanks = list((tpl.get("blanks") or {}).keys())
    if not blanks:
        return None
    # Prefer longer token if exists (e.g., 何尝不是)
    blanks.sort(key=len, reverse=True)
    # random choice among top 2 to add variety
    if len(blanks) >= 2:
        return random.choice(blanks[:2])
    return blanks[0]

def _build_stem_for_type(gtype: str, blank_token: str) -> Tuple[str, bool]:
    tpl = GRAMMAR_TEMPLATES.get(gtype) or {}
    stem_tpl = (tpl.get("blanks") or {}).get(blank_token)
    if not stem_tpl:
        return "", False
    # ensure has ___ marker
    if "___" not in stem_tpl:
        stem_tpl = stem_tpl.replace(blank_token, "___", 1)
    return stem_tpl, True

def _distractors_for_type(gtype: str, blank_token: str) -> List[str]:
    tpl = GRAMMAR_TEMPLATES.get(gtype) or {}
    return list((tpl.get("distractors") or {}).get(blank_token) or [])

# --- Sentence-order helpers (real sentence from stories) ---

_SENT_SPLIT_RE = re.compile(r"[。！？!?;\n]+")

# common function words (multi-char first for greedy matching)
_SINGLE_FUNCTION_CHARS = set(list('我你他她它们的了呢吗吧很也都就才再不没在和跟与对把被把让给向从到会能要想去来是要把着过') + ['啊','呀','哦'])

_FUNCTION_WORDS = [
    "何尝不是","尽管","虽然","但是","可是","如果","只要","因为","所以","于是","因此",
    "不仅","而且","连","都","把","被",
    "正在","已经","一直","马上","可能","应该","必须","可以","不要","别",
    "的时候","以后","以前","后来","然后","于是","因为","所以",
]

def _split_sentences(text: str) -> List[str]:
    if not text:
        return []
    parts = [p.strip() for p in _SENT_SPLIT_RE.split(text) if p.strip()]
    # restore punctuation '.' as token later; keep as sentence without punctuation
    return parts

def _build_match_words(vocab_words: Optional[List[str]] = None, grammar_tokens: Optional[List[str]] = None) -> Tuple[List[str], set, set, set]:
    func_set = set(_FUNCTION_WORDS)
    vocab_set = set((w or "").strip() for w in (vocab_words or []) if (w or "").strip())
    grammar_set = set((g or "").strip() for g in (grammar_tokens or []) if (g or "").strip())

    match_words = list(func_set) + list(grammar_set) + [w for w in vocab_set if len(w) >= 2]
    match_words = _uniq([w for w in match_words if w])
    match_words.sort(key=len, reverse=True)
    return match_words, vocab_set, grammar_set, func_set

def _smart_merge_once(toks: List[str], vocab_set: set, func_set: set) -> List[str]:
    """
    Merge one pair to reduce token count, but avoid unnatural merges:
    - Only merge a token that is a single-char function word if the merged pair is a known vocab word.
    - Prefer merges that create a known vocab word.
    - Otherwise merge adjacent "content" single chars (not function chars) into 2-char chunks.
    """
    if len(toks) < 2:
        return toks

    best_i = None
    best_score = -10**9

    for i in range(len(toks) - 1):
        a, b = toks[i], toks[i+1]
        pair = a + b

        # Disallow merging around function words unless it forms vocab
        a_is_func = (a in _SINGLE_FUNCTION_CHARS) or (a in func_set)
        b_is_func = (b in _SINGLE_FUNCTION_CHARS) or (b in func_set)

        if (a_is_func or b_is_func) and (pair not in vocab_set):
            continue

        score = 0
        if pair in vocab_set:
            score += 100 + len(pair)
        else:
            # prefer merging two single non-function chars
            if len(a) == 1 and len(b) == 1 and (not a_is_func) and (not b_is_func):
                score += 20
            # small bonus for short merged length
            score += 5 - (len(pair) - 2)

        if score > best_score:
            best_score = score
            best_i = i

    if best_i is None:
        # absolute fallback: merge the smallest adjacent pair that doesn't include function words
        best_i, best_len = 0, 10**9
        for i in range(len(toks) - 1):
            a, b = toks[i], toks[i+1]
            if (a in _SINGLE_FUNCTION_CHARS) or (b in _SINGLE_FUNCTION_CHARS) or (a in func_set) or (b in func_set):
                continue
            l = len(a) + len(b)
            if l < best_len:
                best_len = l
                best_i = i

    merged = toks[best_i] + toks[best_i+1]
    return toks[:best_i] + [merged] + toks[best_i+2:]

def _dp_tokenize(sentence: str, match_words: List[str], vocab_set: set, grammar_set: set, func_set: set) -> List[str]:
    s = (sentence or "").strip()
    if not s:
        return []
    if " " in s:
        return [t for t in s.split(" ") if t]

    s = s.replace("“", "").replace("”", "").replace("\"", "").replace("'", "").replace("（", "").replace("）", "")

    n = len(s)
    by_start: List[List[str]] = [[] for _ in range(n)]
    for w in match_words:
        if not w or len(w) > 10:
            continue
        start = 0
        while True:
            idx = s.find(w, start)
            if idx == -1:
                break
            by_start[idx].append(w)
            start = idx + 1

    for i in range(n):
        by_start[i].append(s[i])

    dp_score = [-10**9] * (n + 1)
    dp_next: List[Optional[Tuple[str, int]]] = [None] * (n + 1)
    dp_score[n] = 0

    for i in range(n - 1, -1, -1):
        candidates = list(dict.fromkeys(by_start[i]))
        candidates.sort(key=len, reverse=True)

        best_score = -10**9
        best_step = None
        for w in candidates:
            j = i + len(w)
            if j > n:
                continue

            base = 0
            if w in vocab_set:
                base += 12
            elif w in grammar_set:
                base += 8
            elif w in func_set or w in _SINGLE_FUNCTION_CHARS:
                base += 6
            else:
                base += max(1, len(w))

            base -= 3  # token penalty
            if len(w) == 2 and w[0] in _SINGLE_FUNCTION_CHARS:
                base -= 2

            cand = base + dp_score[j]
            if cand > best_score:
                best_score = cand
                best_step = (w, j)

        if best_step:
            dp_score[i] = best_score
            dp_next[i] = best_step

    toks: List[str] = []
    i = 0
    while i < n and dp_next[i] is not None:
        w, j = dp_next[i]
        toks.append(w)
        i = j

    toks = [t for t in toks if t and t.strip()]
    toks = [t for t in toks if t not in ["，", ",", "。", ".", "！", "？", "；", ";", "、", "：", ":", "…"]]

    # Merge adjacent tokens if they form a vocab word
    if vocab_set:
        merged: List[str] = []
        k = 0
        while k < len(toks):
            if k + 1 < len(toks):
                pair = toks[k] + toks[k+1]
                if pair in vocab_set:
                    merged.append(pair)
                    k += 2
                    continue
                if k + 2 < len(toks):
                    triple = toks[k] + toks[k+1] + toks[k+2]
                    if triple in vocab_set:
                        merged.append(triple)
                        k += 3
                        continue
            merged.append(toks[k])
            k += 1
        toks = merged

    # Keep 4-8 tokens (punctuation added later -> up to 9)
    while len(toks) > 8:
        toks = _smart_merge_once(toks, vocab_set, func_set)

    while len(toks) < 4:
        longest_i = max(range(len(toks)), key=lambda k: len(toks[k]))
        tok = toks[longest_i]
        if len(tok) <= 1:
            break
        mid = max(1, len(tok)//2)
        toks = toks[:longest_i] + [tok[:mid], tok[mid:]] + toks[longest_i+1:]

    return toks

def _segment_sentence(sentence: str, vocab_words: Optional[List[str]] = None, grammar_tokens: Optional[List[str]] = None) -> List[str]:
    match_words, vocab_set, grammar_set, func_set = _build_match_words(vocab_words=vocab_words, grammar_tokens=grammar_tokens)
    return _dp_tokenize(sentence, match_words, vocab_set, grammar_set, func_set)

def _pick_real_sentence_from_stories(stories: List[Dict[str, Any]], *, min_len: int = 8, max_len: int = 26,
                                     vocab_words: Optional[List[str]] = None,
                                     grammar_tokens: Optional[List[str]] = None,
                                     target_word: Optional[str] = None) -> Optional[Dict[str, Any]]:
    vocab_set = set((v or "").strip() for v in (vocab_words or []) if (v or "").strip())
    grammar_set = set((g or "").strip() for g in (grammar_tokens or []) if (g or "").strip() and str(g) != "None")
    grammar_short = set([g for g in grammar_set if 1 <= len(g) <= 6])

    candidates = []
    for st in stories or []:
        text = (st.get("chinese_text") or "").strip()
        for sent in _split_sentences(text):
            s = sent.strip().replace("“","").replace("”","").replace("\"","").replace("'","")
            if not s:
                continue
            if min_len <= len(s) <= max_len:
                hits = 0
                for w in vocab_set:
                    if len(w) >= 2 and w in s:
                        hits += 1

                tw = (target_word or "").strip()
                target_bonus = 3 if (tw and tw in s) else 0

                ghits = 0
                for g in grammar_short:
                    if g in s:
                        ghits += 1

                length_bonus = (2 if 10 <= len(s) <= 20 else 0) + (1 if 8 <= len(s) <= 26 else 0)
                score = hits + target_bonus + (2 * ghits) + length_bonus
                candidates.append({"sentence": s, "story_id": st.get("id"), "score": score, "ghits": ghits})

    if candidates:
        candidates.sort(key=lambda x: (x["score"], len(x["sentence"])), reverse=True)
        top = candidates[:5]
        return random.choice(top)

    # fallback: try any sentence
    for st in stories or []:
        text = (st.get("chinese_text") or "").strip()
        parts = _split_sentences(text)
        if parts:
            s = parts[0].strip()
            if s:
                s = s.replace("“","").replace("”","").replace("\"","").replace("'","")
                return {"sentence": s[:max_len], "story_id": st.get("id"), "score": 0}
    return None

def _make_order_tokens(sentence: str, vocab_words: Optional[List[str]] = None, grammar_tokens: Optional[List[str]] = None) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    toks = _segment_sentence(sentence, vocab_words=vocab_words, grammar_tokens=grammar_tokens)

    # Add punctuation token at end for realism
    if sentence and not sentence.endswith(("。","！","？","!","?")):
        end_punc = "。"
    else:
        end_punc = sentence[-1] if sentence else "。"

    toks_correct = toks + [end_punc]

    # Keep total tokens manageable for UI
    while len(toks_correct) > 9:
        # keep last token as punctuation
        core = toks_correct[:-1]
        core = _smart_merge_once(core, set((v or '').strip() for v in (vocab_words or []) if (v or '').strip()), set(_FUNCTION_WORDS))
        toks_correct = core + [toks_correct[-1]]

    def with_ids(toks_list):
        return [{"id": f"t{idx+1}", "text": t} for idx, t in enumerate(toks_list)]

    correct_objs = with_ids(toks_correct)
    shuffled = correct_objs[:]
    random.shuffle(shuffled)
    return shuffled, correct_objs
@dataclass
class QuizTemplate:
    id: int
    name: str
    quiz_type: str
    question_count: int
    hsk_level: Optional[int]
    category: Optional[str]

@dataclass
class QuizConfig:
    source_type: str  # lesson|unit|vocab_ids
    lesson_id: Optional[int]
    unit_id: Optional[int]
    lesson_ids: Optional[List[int]]
    vocab_ids: Optional[List[int]] = None
    grammar_ids: Optional[List[int]] = None
    question_mix: List[Dict[str, Any]] = None
    distractor_strategy: str = "same_hsk_level"
    distractor_count: int = 3
    question_type_configs: Dict[str, Any] = None
    review_ratio: float = 0.2

def load_template_and_config(conn, *, scope: str, lesson_id: Optional[int], unit_id: Optional[int],
                             quiz_template_id: Optional[int] = None) -> Tuple[QuizTemplate, QuizConfig]:
    cur = conn.cursor()
    if quiz_template_id:
        cur.execute("""
            SELECT qt.id, qt.name, qt.quiz_type, qt.question_count, qt.hsk_level, qt.category,
                   qtc.lesson_id, qtc.unit_id, qtc.config_json
            FROM quiz_templates qt
            JOIN quiz_template_configs qtc ON qtc.quiz_template_id = qt.id
            WHERE qt.id = ?
            LIMIT 1
        """, (quiz_template_id,))
    else:
        if scope == "lesson" and lesson_id:
            cur.execute("""
                SELECT qt.id, qt.name, qt.quiz_type, qt.question_count, qt.hsk_level, qt.category,
                       qtc.lesson_id, qtc.unit_id, qtc.config_json
                FROM quiz_templates qt
                JOIN quiz_template_configs qtc ON qtc.quiz_template_id = qt.id
                WHERE qtc.lesson_id = ? AND qt.is_active = 1 AND (qt.category = 'lesson' OR qt.quiz_type LIKE '%lesson%')
                ORDER BY qt.id DESC
                LIMIT 1
            """, (lesson_id,))
        elif scope == "unit_checkpoint" and unit_id:
            cur.execute("""
                SELECT qt.id, qt.name, qt.quiz_type, qt.question_count, qt.hsk_level, qt.category,
                       qtc.lesson_id, qtc.unit_id, qtc.config_json
                FROM quiz_templates qt
                JOIN quiz_template_configs qtc ON qtc.quiz_template_id = qt.id
                WHERE qtc.unit_id = ? AND qt.is_active = 1 AND (qt.category = 'checkpoint' OR qt.quiz_type LIKE '%checkpoint%')
                ORDER BY qt.id DESC
                LIMIT 1
            """, (unit_id,))
        else:
            raise ValueError("scope must be 'lesson' (lesson_id) or 'unit_checkpoint' (unit_id) or provide quiz_template_id")

    row = cur.fetchone()
    if not row:
        # Fallback: build a reasonable default config (keeps the system resilient)
        # This can happen if a lesson/unit exists but hasn't been assigned a specific template yet.
        # We generate a default mixed quiz with grammar + sentence_order sourced from stories/dialogues.
        # (Frontend can still override question_count.)
        # NOTE: we do NOT insert anything into DB here; it's runtime-only.
        hsk = None
        try:
            if scope == "lesson" and lesson_id:
                cur.execute("SELECT hsk_level FROM lessons WHERE id=? LIMIT 1", (int(lesson_id),))
                r2 = cur.fetchone()
                if r2:
                    hsk = int(r2[0])
            elif scope.startswith("unit") and unit_id:
                cur.execute("SELECT hsk_level FROM units WHERE id=? LIMIT 1", (int(unit_id),))
                r2 = cur.fetchone()
                if r2:
                    hsk = int(r2[0])
        except Exception:
            hsk = None

        # pick any active template as metadata (optional)
        cur.execute("""
            SELECT id, name, quiz_type, question_count, hsk_level, category
            FROM quiz_templates
            WHERE is_active=1 AND (category=? OR category IS NULL)
            ORDER BY CASE WHEN hsk_level IS NULL THEN 1 ELSE 0 END, id ASC
            LIMIT 1
        """, ("lesson" if scope == "lesson" else "unit",))
        trow = cur.fetchone()
        tpl = QuizTemplate(
            id=int(trow["id"]) if trow else 0,
            name=trow["name"] if trow else "Default Practice",
            quiz_type=trow["quiz_type"] if trow else "lesson_mixed",
            question_count=int(trow["question_count"]) if trow else 20,
            hsk_level=int(trow["hsk_level"]) if (trow and trow["hsk_level"] is not None) else hsk,
            category=trow["category"] if trow else ("lesson" if scope == "lesson" else "unit"),
        )

        mix = [
            {"type": "meaning_choice", "count": 8},
            {"type": "listening_choice", "count": 4},
            {"type": "pinyin_input", "count": 4},
            {"type": "sentence_order", "count": 2},
            {"type": "grammar_choice", "count": 2},
        ]

        cfg = QuizConfig(
            source_type="lesson" if scope == "lesson" else "unit",
            lesson_id=int(lesson_id) if lesson_id else None,
            unit_id=int(unit_id) if unit_id else None,
            lesson_ids=[int(lesson_id)] if lesson_id else None,
            vocab_ids=None,
            grammar_ids=None,
            question_mix=mix,
            distractor_strategy="same_hsk_level",
            distractor_count=3,
            question_type_configs={
                "grammar_choice": {"prefer_story_sentence": True, "include_explanation": True},
                "sentence_order": {},
            },
            review_ratio=0.2,
        )
        return tpl, cfg

    tpl = QuizTemplate(
        id=row["id"],
        name=row["name"],
        quiz_type=row["quiz_type"],
        question_count=int(row["question_count"] or 10),
        hsk_level=row["hsk_level"],
        category=row["category"],
    )
    cfg_raw = json.loads(row["config_json"])
    source = cfg_raw.get("source", {}) or {}
    source_type = source.get("type") or ("lesson" if row["lesson_id"] else "unit")
    lesson_ids = source.get("lesson_ids")
    cfg = QuizConfig(
        source_type=source_type,
        lesson_id=source.get("lesson_id") or row["lesson_id"],
        unit_id=source.get("unit_id") or row["unit_id"],
        lesson_ids=lesson_ids,
        vocab_ids=source.get("vocab_ids"),
        grammar_ids=source.get("grammar_ids"),
        question_mix=cfg_raw.get("question_mix", []),
        distractor_strategy=(cfg_raw.get("distractors", {}) or {}).get("strategy", "same_hsk_level"),
        distractor_count=int((cfg_raw.get("distractors", {}) or {}).get("count", 3)),
        question_type_configs=cfg_raw.get("question_type_configs", {}) or {},
        review_ratio=float(cfg_raw.get("review_ratio", 0.2) or 0.2),
    )
    return tpl, cfg

def _get_lesson_ids_for_config(conn, cfg: QuizConfig) -> List[int]:
    if cfg.source_type == "lesson" and cfg.lesson_id:
        return [int(cfg.lesson_id)]
    if cfg.lesson_ids:
        return [int(x) for x in cfg.lesson_ids]
    if cfg.unit_id:
        cur = conn.cursor()
        cur.execute("""
            SELECT lesson_id
            FROM unit_skills
            WHERE unit_id = ? AND lesson_id IS NOT NULL
            ORDER BY skill_num
        """, (cfg.unit_id,))
        return [int(r["lesson_id"]) for r in cur.fetchall() if r["lesson_id"]]
    return []

def _fetch_vocab_for_lessons(conn, lesson_ids: List[int]) -> List[Dict[str, Any]]:
    if not lesson_ids:
        return []
    cur = conn.cursor()
    qmarks = ",".join(["?"] * len(lesson_ids))
    cur.execute(f"""
        SELECT DISTINCT v.id, v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.audio_url, v.image_url, v.hsk_level, v.hsk_band, v.category
        FROM lesson_vocabulary lv
        JOIN vocabulary v ON v.id = lv.vocabulary_id
        WHERE lv.lesson_id IN ({qmarks})
    """, lesson_ids)
    return [dict(r) for r in cur.fetchall()]

def _fetch_grammar_for_lessons(conn, lesson_ids: List[int]) -> List[Dict[str, Any]]:
    if not lesson_ids:
        return []
    cur = conn.cursor()
    qmarks = ",".join(["?"] * len(lesson_ids))
    cur.execute(f"""
        SELECT DISTINCT gp.id, gp.code, gp.name_vi, gp.explanation_vi, gp.pattern, gp.hsk_band, gp.difficulty_level
        FROM lesson_grammar lg
        JOIN grammar_points gp ON gp.id = lg.grammar_id
        WHERE lg.lesson_id IN ({qmarks})
        ORDER BY gp.id
    """, lesson_ids)
    return [dict(r) for r in cur.fetchall()]

def _fetch_random_sentences(conn, limit: int = 120) -> List[str]:
    cur = conn.cursor()
    sentences: List[str] = []
    # Micro-stories
    try:
        cur.execute("SELECT chinese_text FROM micro_stories WHERE chinese_text IS NOT NULL ORDER BY RANDOM() LIMIT ?", (limit,))
        for r in cur.fetchall():
            txt = (r["chinese_text"] or "").strip()
            if txt:
                sentences.append(txt)
    except Exception:
        pass
    # Dialogues (if exists)
    try:
        cur.execute("""
        SELECT dl.chinese_text
        FROM dialog_lines dl
        JOIN conversations c ON c.id = dl.conversation_id
        WHERE dl.chinese_text IS NOT NULL AND length(dl.chinese_text) > 0
        ORDER BY RANDOM()
        LIMIT ?
    """, (limit,))
        for r in cur.fetchall():
            txt = (r["chinese_text"] or "").strip()
            if txt:
                sentences.append(txt)
    except Exception:
        pass
    return sentences

def _fetch_micro_stories_for_lessons(conn, lesson_ids: List[int]) -> List[Dict[str, Any]]:
    if not lesson_ids:
        return []
    cur = conn.cursor()
    qmarks = ",".join(["?"] * len(lesson_ids))
    cur.execute(f"""
        SELECT ms.id, ms.title_vi, ms.title_zh, ms.chinese_text, ms.pinyin, ms.vietnamese_text, ms.audio_url
        FROM lesson_micro_stories lms
        JOIN micro_stories ms ON ms.id = lms.story_id
        WHERE lms.lesson_id IN ({qmarks})
        ORDER BY lms.lesson_id, lms.position
    """, lesson_ids)
    return [dict(r) for r in cur.fetchall()]



def _fetch_dialogue_lines_for_lessons(conn, lesson_ids: List[int], limit_lines: int = 200) -> List[Dict[str, Any]]:
    """Return dialogue lines mapped to lessons as story-like dicts with chinese_text.

    Uses lesson_conversations -> conversations -> dialog_lines.
    """
    if not lesson_ids:
        return []
    cur = conn.cursor()
    # check mapping table existence
    try:
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lesson_conversations'")
        if not cur.fetchone():
            return []
    except Exception:
        return []

    placeholders = ",".join(["?"] * len(lesson_ids))
    out: List[Dict[str, Any]] = []
    try:
        cur.execute(f"""
            SELECT dl.id AS line_id, dl.conversation_id, dl.chinese_text, c.hsk_level, lc.lesson_id
            FROM lesson_conversations lc
            JOIN conversations c ON c.id = lc.conversation_id
            JOIN dialog_lines dl ON dl.conversation_id = c.id
            WHERE lc.lesson_id IN ({placeholders})
              AND dl.chinese_text IS NOT NULL AND length(dl.chinese_text) > 0
            ORDER BY lc.position ASC, dl.line_order ASC
            LIMIT ?
        """, (*[int(x) for x in lesson_ids], int(limit_lines)))
        for r in cur.fetchall():
            txt = (r["chinese_text"] or "").strip()
            if not txt:
                continue
            out.append({
                "id": f"l-dlg-{r['lesson_id']}-{r['conversation_id']}-{r['line_id']}",
                "title_vi": None,
                "title_zh": None,
                "chinese_text": txt,
                "pinyin": None,
                "vietnamese_text": None,
                "audio_url": None,
                "_source": "lesson_dialog_line",
                "_conversation_id": r["conversation_id"],
                "_lesson_id": r["lesson_id"],
                "_hsk_level": r["hsk_level"],
            })
    except Exception:
        return []
    return out

def _fetch_vocab_by_ids(conn, vocab_ids: List[int]) -> List[Dict[str, Any]]:
    if not vocab_ids:
        return []
    cur = conn.cursor()
    qmarks = ",".join(["?"] * len(vocab_ids))
    cur.execute(f"""
        SELECT v.id, v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.audio_url, v.image_url, v.hsk_level, v.hsk_band, v.category
        FROM vocabulary v
        WHERE v.id IN ({qmarks})
    """, vocab_ids)
    rows = [dict(r) for r in cur.fetchall()]
    rows.sort(key=lambda r: vocab_ids.index(r["id"]) if r["id"] in vocab_ids else 999999)
    return rows

def _fetch_grammar_by_ids(conn, grammar_ids: List[int]) -> List[Dict[str, Any]]:
    if not grammar_ids:
        return []
    cur = conn.cursor()
    qmarks = ",".join(["?"] * len(grammar_ids))
    cur.execute(f"""
        SELECT gp.id, gp.code, gp.name_vi, gp.explanation_vi, gp.pattern, gp.hsk_band, gp.difficulty_level
        FROM grammar_points gp
        WHERE gp.id IN ({qmarks})
    """, grammar_ids)
    rows = [dict(r) for r in cur.fetchall()]
    rows.sort(key=lambda r: grammar_ids.index(r["id"]) if r["id"] in grammar_ids else 999999)
    return rows

def _fetch_grammar_examples(conn, grammar_id: int, limit: int = 5) -> List[Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute("""
        SELECT id, grammar_id, chinese, pinyin, vietnamese, audio_url
        FROM grammar_point_examples
        WHERE grammar_id = ?
        ORDER BY id
        LIMIT ?
    """, (grammar_id, limit))
    return [dict(r) for r in cur.fetchall()]

def _srs_pick_review_items(conn, user_id: int, *, vocab_limit: int, grammar_limit: int) -> Tuple[List[int], List[int]]:
    """Pick due review items for 20% mix: vocabulary_ids + grammar_ids."""
    cur = conn.cursor()
    today = _today_iso()
    vocab_ids: List[int] = []
    grammar_ids: List[int] = []

    # 1) Due vocab from SRS table
    cur.execute("""
        SELECT vocabulary_id, next_review_date, stage, total_reviews, correct_reviews
        FROM user_vocabulary_srs
        WHERE user_id = ?
          AND (next_review_date IS NULL OR next_review_date <= ?)
        ORDER BY
          CASE WHEN next_review_date IS NULL THEN 0 ELSE 1 END,
          next_review_date ASC
        LIMIT ?
    """, (user_id, today, max(10, vocab_limit * 4)))
    vocab_ids += [int(r["vocabulary_id"]) for r in cur.fetchall() if r["vocabulary_id"]]

    # 2) High-error vocab
    cur.execute("""
        SELECT vocabulary_id
        FROM user_error_profile
        WHERE user_id = ? AND vocabulary_id IS NOT NULL
        ORDER BY error_count DESC, last_error_at DESC
        LIMIT ?
    """, (user_id, max(10, vocab_limit * 4)))
    vocab_ids += [int(r["vocabulary_id"]) for r in cur.fetchall() if r["vocabulary_id"]]

    # 3) High-error grammar
    cur.execute("""
        SELECT grammar_id
        FROM user_error_profile
        WHERE user_id = ? AND grammar_id IS NOT NULL
        ORDER BY error_count DESC, last_error_at DESC
        LIMIT ?
    """, (user_id, max(10, grammar_limit * 4)))
    grammar_ids += [int(r["grammar_id"]) for r in cur.fetchall() if r["grammar_id"]]

    vocab_ids = _uniq(vocab_ids)[:vocab_limit]
    grammar_ids = _uniq(grammar_ids)[:grammar_limit]
    return vocab_ids, grammar_ids

def _mk_qid(prefix: str) -> str:
    return f"{prefix}_{random.randint(100000, 999999)}"

def _generate_meaning_choice(conn, vocab_row: Dict[str, Any], distractor_strategy: str, distractor_count: int,
                            pool_meanings: Optional[List[str]] = None) -> Dict[str, Any]:
    correct = (vocab_row.get("vietnamese_meaning") or "").strip()
    if not correct:
        correct = "(chưa có nghĩa)"
    hsk_level = vocab_row.get("hsk_level")
    hsk_band = vocab_row.get("hsk_band")
    distractors = _choose_distractors_vocab(
        conn,
        correct_vocab_id=int(vocab_row["id"]),
        correct_value=correct,
        n=max(1, distractor_count),
        strategy=distractor_strategy,
        hsk_level=hsk_level,
        hsk_band=hsk_band,
        pool_values=pool_meanings
    )
    options = distractors + [correct]
    options = _uniq([o for o in options if o])
    while len(options) < 4:
        options.append(f"(nhiễu {len(options)+1})")
    random.shuffle(options)
    return {
        "id": _mk_qid("mc"),
        "type": "meaning_choice",
        "prompt": vocab_row.get("simplified") or "",
        "pinyin": vocab_row.get("pinyin"),
        "options": options[:4],
        "answer_index": options[:4].index(correct) if correct in options[:4] else 0,
        "meta": {"vocabulary_id": vocab_row.get("id"), "review": bool(vocab_row.get("_is_review"))},
    }

def _generate_listening_choice(conn, vocab_row: Dict[str, Any], distractor_strategy: str, distractor_count: int) -> Dict[str, Any]:
    # prompt is audio; for now we still show hanzi for easier debugging
    correct = (vocab_row.get("simplified") or "").strip()
    hsk_level = vocab_row.get("hsk_level")
    hsk_band = vocab_row.get("hsk_band")
    distractors = _choose_distractors_zh(conn, correct_text=correct, n=max(1, distractor_count),
                                        strategy=distractor_strategy, hsk_level=hsk_level, hsk_band=hsk_band)
    options = distractors + [correct]
    options = _uniq([o for o in options if o])
    while len(options) < 4:
        options.append(f"(nhiễu {len(options)+1})")
    random.shuffle(options)
    return {
        "id": _mk_qid("lc"),
        "type": "listening_choice",
        "prompt": "Nghe và chọn từ đúng",
        "audio_url": vocab_row.get("audio_url"),
        "options": options[:4],
        "answer_index": options[:4].index(correct) if correct in options[:4] else 0,
        "meta": {"vocabulary_id": vocab_row.get("id"), "review": bool(vocab_row.get("_is_review"))},
    }

def _generate_pinyin_input(vocab_row: Dict[str, Any]) -> Dict[str, Any]:
    # For MVP, we return correct_answer so frontend can check offline.
    # In production, backend should validate on submit and not reveal correct.
    correct = (vocab_row.get("pinyin") or "").strip()
    return {
        "id": _mk_qid("pi"),
        "type": "pinyin_input",
        "prompt": f"Nhập pinyin cho: {vocab_row.get('simplified') or ''}",
        "hanzi": vocab_row.get("simplified"),
        "options": [],
        "correct_answer": correct,
        "meta": {"vocabulary_id": vocab_row.get("id"), "review": bool(vocab_row.get("_is_review"))},
    }

def _generate_sentence_order(conn, vocab_row: Dict[str, Any], story_pool: Optional[List[Dict[str, Any]]] = None,
                            vocab_words: Optional[List[str]] = None, grammar_tokens: Optional[List[str]] = None) -> Dict[str, Any]:
    story_pool = _ensure_story_pool(conn, story_pool, hsk_level=vocab_row.get('hsk_level'), hsk_band=vocab_row.get('hsk_band'))
    picked = _pick_real_sentence_from_stories(story_pool or [], vocab_words=vocab_words, grammar_tokens=grammar_tokens, target_word=(vocab_row.get('simplified') or '').strip())
    if picked and picked.get("sentence"):
        sentence = picked["sentence"]
        shuffled, correct_objs = _make_order_tokens(sentence, vocab_words=vocab_words, grammar_tokens=grammar_tokens)
        return {
            "id": _mk_qid("so"),
            "type": "sentence_order",
            "prompt": "Sắp xếp câu đúng",
            "tokens": shuffled,
            "correct_tokens": correct_objs,
            "options": [],
            "meta": {
                "story_id": picked.get("story_id"),
                "source_sentence": sentence,
                "vocabulary_id": vocab_row.get("id"),
                "review": bool(vocab_row.get("_is_review")),
            },
        }

    # fallback: try any real sentence from fallback pool (relaxed)
    picked2 = _pick_real_sentence_from_stories(story_pool or [], min_len=6, max_len=40, vocab_words=vocab_words, grammar_tokens=grammar_tokens, target_word=(vocab_row.get('simplified') or '').strip())
    if picked2 and picked2.get("sentence"):
        sentence = picked2["sentence"]
        shuffled, correct_objs = _make_order_tokens(sentence, vocab_words=vocab_words, grammar_tokens=grammar_tokens)
        return {
            "id": _mk_qid("so"),
            "type": "sentence_order",
            "prompt": "Sắp xếp câu đúng",
            "tokens": shuffled,
            "correct_tokens": correct_objs,
            "options": [],
            "meta": {
                "story_id": picked2.get("story_id"),
                "source_sentence": sentence,
                "vocabulary_id": vocab_row.get("id"),
                "review": bool(vocab_row.get("_is_review")),
                "fallback": True,
            },
        }

    # ultimate fallback: try global random natural sentence before templates
    try:
        pool = _fetch_random_sentences(conn, limit=80)
        if pool:
            s = random.choice(pool)
            s = s.strip()
            if s.endswith("。"):
                s = s[:-1]
            if 6 <= len(s) <= 40:
                shuffled, correct_objs = _make_order_tokens(s, vocab_words=vocab_words, grammar_tokens=grammar_tokens)
                return {
                    "id": _mk_qid("so"),
                    "type": "sentence_order",
                    "prompt": "Sắp xếp câu đúng",
                    "tokens": shuffled,
                    "correct_tokens": correct_objs,
                    "options": [],
                    "meta": {"vocabulary_id": vocab_row.get("id"), "review": bool(vocab_row.get("_is_review")), "fallback": "global_sentence"},
                }
    except Exception:
        pass

    # ultimate fallback: simple template with vocab
    word = (vocab_row.get("simplified") or "").strip()
    sentence = f"我喜欢{word}。" if word else "我喜欢学习。"
    shuffled, correct_objs = _make_order_tokens(sentence.replace("。",""), vocab_words=vocab_words, grammar_tokens=grammar_tokens)
    return {
        "id": _mk_qid("so"),
        "type": "sentence_order",
        "prompt": "Sắp xếp câu đúng",
        "tokens": shuffled,
        "correct_tokens": correct_objs,
        "options": [],
        "meta": {"vocabulary_id": vocab_row.get("id"), "review": bool(vocab_row.get("_is_review"))},
    }

def _generate_reading_mcq_from_story(story: Dict[str, Any]) -> Dict[str, Any]:
    text = (story.get("chinese_text") or "").strip()
    if not text:
        text = "（暂无阅读文本）"
    excerpt = text[:80] + ("…" if len(text) > 80 else "")
    correct = (story.get("title_vi") or "Chủ đề").strip() or "Chủ đề"
    # distractors: other random story titles
    return {
        "id": _mk_qid("rm"),
        "type": "reading_mcq",
        "prompt": f"Đọc đoạn sau và chọn chủ đề đúng:\n{excerpt}",
        "options": [],  # filled later in batch with distractors
        "correct_answer": correct,
        "meta": {"story_id": story.get("id")},
    }

def _generate_cloze_paragraph(conn, story: Dict[str, Any], vocab_pool: List[Dict[str, Any]],
                             distractor_strategy: str, distractor_count: int) -> Optional[Dict[str, Any]]:
    text = (story.get("chinese_text") or "").strip()
    if not text:
        return None
    # find vocab words that appear in story text
    candidates = [v for v in vocab_pool if v.get("simplified") and v["simplified"] in text and len(v["simplified"]) <= 6]
    if not candidates:
        return None
    v = random.choice(candidates)
    correct = v["simplified"]
    stem, ok = _blank_out(text, correct)
    if not ok:
        return None
    hsk_level = v.get("hsk_level")
    hsk_band = v.get("hsk_band")
    distractors = _choose_distractors_zh(conn, correct_text=correct, n=max(1, distractor_count),
                                        strategy=distractor_strategy, hsk_level=hsk_level, hsk_band=hsk_band)
    options = distractors + [correct]
    options = _uniq([o for o in options if o])
    while len(options) < 4:
        options.append(f"(nhiễu {len(options)+1})")
    random.shuffle(options)
    return {
        "id": _mk_qid("cp"),
        "type": "cloze_paragraph",
        "prompt": "Điền từ phù hợp vào chỗ trống trong đoạn văn:",
        "stem_zh": stem[:240] + ("…" if len(stem) > 240 else ""),
        "options": options[:4],
        "answer_index": options[:4].index(correct) if correct in options[:4] else 0,
        "meta": {"story_id": story.get("id"), "vocabulary_id": v.get("id")},
    }

def _generate_grammar_choice_fill_blank(
    conn,
    gp: Dict[str, Any],
    distractor_strategy: str,
    distractor_count: int,
    question_type_cfg: Dict[str, Any],
    story_pool: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Grammar choice (fill-blank) — ưu tiên câu thật lấy từ micro_story / dialogue.
    Nếu không tìm được câu thật phù hợp marker/pattern, fallback sang ví dụ trong grammar_point_examples,
    rồi cuối cùng mới dùng template.
    """
    prompt = question_type_cfg.get("prompt_vi") or "Chọn từ/cụm từ phù hợp để điền vào chỗ trống."
    include_expl = bool(question_type_cfg.get("include_explanation", False))
    prefer_story = bool(question_type_cfg.get("prefer_story_sentence", True))

    story_pool = _ensure_story_pool(conn, story_pool, hsk_level=question_type_cfg.get('hsk_level') or None, hsk_band=gp.get('hsk_band'))

    # 1) Story-first (natural)
    if prefer_story:
        got = _try_story_fill_blank(gp, story_pool)
        if got:
            stem_zh, options, ans_idx = got
            return {
                "id": _mk_qid("gc"),
                "type": "grammar_choice",
                "prompt": prompt,
                "options": options,
                "answer_index": ans_idx,
                "stem_zh": stem_zh,
                "explanation": (gp.get("explanation_vi") if include_expl else None),
                "meta": {
                    "grammar_point_id": gp.get("id"),
                    "review": bool(gp.get("_is_review")),
                    "source": "story",
                },
            }

    # 1.5) Synthetic stem for common marker patterns (khi story/examples chưa có)
    pattern = (gp.get("pattern") or "").strip()
    markers = _markers_from_pattern(pattern) if pattern else []
    syn = _synthetic_fill_blank_for_markers(markers)
    if syn:
        stem_zh, correct_tok, distractors = syn
        options = _connector_options(correct_tok, extra_pool=distractors)
        ans_idx = options.index(correct_tok)
        return {
            "id": _mk_qid("gc"),
            "type": "grammar_choice",
            "prompt": prompt,
            "options": options,
            "answer_index": ans_idx,
            "stem_zh": stem_zh,
            "explanation": (gp.get("explanation_vi") if include_expl else None),
            "meta": {
                "grammar_point_id": gp.get("id"),
                "review": bool(gp.get("_is_review")),
                "source": "synthetic",
            },
        }
# 2) Use grammar examples table
    examples = _fetch_grammar_examples(conn, int(gp.get("id") or 0), limit=5)
    pattern = (gp.get("pattern") or "").strip()
    markers = _markers_from_pattern(pattern) if pattern else []
    correct = None

    # Decide a "correct token" from marker set (if any)
    if markers == ["因为", "所以"]:
        correct = "所以"
    elif markers and markers[0] in ("虽然", "尽管") and len(markers) >= 2:
        correct = markers[1]
    elif markers == ["连", "都"]:
        correct = "都"
    elif markers == ["何尝不是"]:
        correct = "何尝"
    elif markers:
        correct = markers[0]
    else:
        correct = _extract_best_token_from_pattern(pattern)

    if examples:
        for ex in examples:
            zh = (ex.get("chinese") or "").strip()
            if not zh:
                continue
            # if we have a target token, prefer sentence containing it
            if correct and correct in zh:
                stem_zh = zh.replace(correct, "____", 1)
                options = _connector_options(correct, extra_pool=markers)
                ans_idx = options.index(correct)
                return {
                    "id": _mk_qid("gc"),
                    "type": "grammar_choice",
                    "prompt": prompt,
                    "options": options,
                    "answer_index": ans_idx,
                    "stem_zh": stem_zh,
                    "explanation": ((ex.get("vietnamese") or gp.get("explanation_vi")) if include_expl else None),
                    "meta": {
                        "grammar_point_id": gp.get("id"),
                        "review": bool(gp.get("_is_review")),
                        "source": "example",
                        "example_id": ex.get("id"),
                    },
                }

    # 3) Fallback templates
    if not correct:
        correct = "的"
    stem_zh = question_type_cfg.get("stem_template") or f"请在句子中选择合适的词：____"
    options = _connector_options(correct, extra_pool=markers)
    if correct not in options:
        options = [correct] + [o for o in options if o != correct]
        options = options[:4]
    if correct not in options:
        options[0] = correct
    random.shuffle(options)
    ans_idx = options.index(correct)

    return {
        "id": _mk_qid("gc"),
        "type": "grammar_choice",
        "prompt": prompt,
        "options": options,
        "answer_index": ans_idx,
        "stem_zh": stem_zh,
        "explanation": (gp.get("explanation_vi") if include_expl else None),
        "meta": {
            "grammar_point_id": gp.get("id"),
            "review": bool(gp.get("_is_review")),
            "source": "template",
        },
    }

def generate_quiz(conn, *, scope: str, lesson_id: Optional[int], unit_id: Optional[int],
                  user_id: Optional[int] = None, quiz_template_id: Optional[int] = None,
                  override_question_count: Optional[int] = None, review_ratio: Optional[float] = None) -> Dict[str, Any]:
    tpl, cfg = load_template_and_config(conn, scope=scope, lesson_id=lesson_id, unit_id=unit_id, quiz_template_id=quiz_template_id)
    lesson_ids = _get_lesson_ids_for_config(conn, cfg)
    vocab_pool = _fetch_vocab_by_ids(conn, cfg.vocab_ids or []) if cfg.source_type == "vocab_ids" else _fetch_vocab_for_lessons(conn, lesson_ids)
    grammar_pool = _fetch_grammar_by_ids(conn, cfg.grammar_ids or []) if (cfg.source_type == "vocab_ids" and (cfg.grammar_ids or [])) else _fetch_grammar_for_lessons(conn, lesson_ids)
    story_pool = _fetch_micro_stories_for_lessons(conn, lesson_ids)
    # add lesson-specific dialogue lines into the sentence bank (for sentence_order & natural cloze)
    dialogue_pool = _fetch_dialogue_lines_for_lessons(conn, lesson_ids)
    if dialogue_pool:
        story_pool = (story_pool or []) + dialogue_pool

    # Ensure we have enough natural language text sources (stories + dialogues + global fallback)
    hsk_level_for_pool = None
    hsk_band_for_pool = None
    try:
        if lesson_id:
            cur = conn.cursor()
            cur.execute("SELECT hsk_level FROM lessons WHERE id=? LIMIT 1", (int(lesson_id),))
            r = cur.fetchone()
            if r:
                hsk_level_for_pool = int(r[0])
                if 1 <= hsk_level_for_pool <= 6:
                    hsk_band_for_pool = str(hsk_level_for_pool)
    except Exception:
        pass
    story_pool = _ensure_story_pool(conn, story_pool, hsk_level=hsk_level_for_pool, hsk_band=hsk_band_for_pool, min_items=14, extra_fetch=80)

    # AUTO-INJECT grammar_choice when lesson has grammar but template mix omitted it
    # (ensures grammar is practiced even if configs were created before grammar_choice existed)
    if grammar_pool:
        has_gc = any((m.get("type") == "grammar_choice") for m in (cfg.question_mix or []))
        if not has_gc:
            # try to carve 2 questions from meaning_choice/sentence_order
            mix = list(cfg.question_mix or [])
            # find a donor type to reduce
            donors = ["meaning_choice", "sentence_order", "pinyin_input", "listening_choice"]
            need = 2
            for d in donors:
                for m in mix:
                    if m.get("type") == d and int(m.get("count", 0)) >= 2 and need > 0:
                        m["count"] = int(m.get("count", 0)) - 2
                        need = 0
                        break
                if need == 0:
                    break
            # if couldn't carve, just append (total may +2; later we trim)
            mix.append({"type": "grammar_choice", "count": 2})
            cfg.question_mix = [m for m in mix if int(m.get("count", 0)) > 0]

    total_from_mix = sum(int(x.get("count", 0)) for x in cfg.question_mix) if cfg.question_mix else 0
    desired_total = override_question_count or (total_from_mix if total_from_mix > 0 else tpl.question_count)
    if desired_total <= 0:
        desired_total = tpl.question_count or 10

    # Normalize config (auto-add grammar_choice when lessons have grammar)
    # Calculate SRS mix ratio (default 20% in lesson/checkpoint, configurable; srs_review handled elsewhere)
        ratio = review_ratio if review_ratio is not None else getattr(cfg, 'review_ratio', 0.2)
    try:
        ratio = float(ratio)
    except Exception:
        ratio = 0.2
    ratio = max(0.0, min(1.0, ratio))
    review_total = int(round(desired_total * ratio))
    if ratio > 0 and desired_total >= 10:
        review_total = max(2, review_total)
    review_total = min(desired_total, max(0, review_total))

    review_vocab_ids: List[int] = []
    review_grammar_ids: List[int] = []

    if user_id:
        # Split review budget: prefer vocab; keep some for grammar if grammar_choice exists in template mix
        has_grammar = any((m.get("type") == "grammar_choice") for m in cfg.question_mix)
        grammar_budget = (review_total // 2) if has_grammar else 0
        vocab_budget = review_total - grammar_budget
        review_vocab_ids, review_grammar_ids = _srs_pick_review_items(conn, int(user_id), vocab_limit=vocab_budget, grammar_limit=grammar_budget)

    review_vocab_rows = {r["id"]: r for r in _fetch_vocab_by_ids(conn, review_vocab_ids)}
    for vid in list(review_vocab_rows.keys()):
        review_vocab_rows[vid]["_is_review"] = True

    review_grammar_rows = {r["id"]: r for r in _fetch_grammar_by_ids(conn, review_grammar_ids)}
    for gid in list(review_grammar_rows.keys()):
        review_grammar_rows[gid]["_is_review"] = True

    # Create queues
    review_vocab_queue = list(review_vocab_rows.values())
    review_grammar_queue = list(review_grammar_rows.values())
    random.shuffle(review_vocab_queue)
    random.shuffle(review_grammar_queue)

    # pools for distractors
    meanings_in_lesson = [v.get("vietnamese_meaning") for v in vocab_pool if v.get("vietnamese_meaning")]
    meanings_in_lesson = [m for m in meanings_in_lesson if m]

    # Generate questions by mix
    questions: List[Dict[str, Any]] = []
    for mix in cfg.question_mix:
        qtype = mix.get("type")
        count = int(mix.get("count", 0))
        if count <= 0:
            continue

        if qtype in ("meaning_choice", "listening_choice", "pinyin_input", "sentence_order"):
            # choose vocab rows; prioritize review queue
            # If not enough, fill from lesson pool.
            chosen_rows: List[Dict[str, Any]] = []
            while review_vocab_queue and len(chosen_rows) < count:
                chosen_rows.append(review_vocab_queue.pop(0))
            if len(chosen_rows) < count:
                rest = _pick_unique(vocab_pool, count - len(chosen_rows), key="id")
                chosen_rows += rest

            for v in chosen_rows:
                if qtype == "meaning_choice":
                    questions.append(_generate_meaning_choice(conn, v, cfg.distractor_strategy, cfg.distractor_count, pool_meanings=meanings_in_lesson))
                elif qtype == "listening_choice":
                    questions.append(_generate_listening_choice(conn, v, cfg.distractor_strategy, cfg.distractor_count))
                elif qtype == "pinyin_input":
                    questions.append(_generate_pinyin_input(v))
                elif qtype == "sentence_order":
                    questions.append(_generate_sentence_order(conn, v, story_pool=story_pool, vocab_words=[(x.get('simplified') or '').strip() for x in vocab_pool if (x.get('simplified') or '').strip()], grammar_tokens=[_extract_best_token_from_pattern((g.get('pattern') or '')) for g in grammar_pool if (g.get('pattern') or '')]))

        elif qtype == "grammar_choice":
            qcfg = cfg.question_type_configs.get("grammar_choice", {}) or {}
            chosen_gps: List[Dict[str, Any]] = []
            while review_grammar_queue and len(chosen_gps) < count:
                chosen_gps.append(review_grammar_queue.pop(0))
            if len(chosen_gps) < count:
                rest = _pick_unique(grammar_pool, count - len(chosen_gps), key="id")
                chosen_gps += rest

            for gp in chosen_gps:
                questions.append(_generate_grammar_choice_fill_blank(conn, gp, cfg.distractor_strategy, cfg.distractor_count, qcfg, story_pool=story_pool))

        elif qtype in ("reading_mcq", "reading_paragraph_mcq"):
            # Use micro story titles as options
            stories = story_pool[:] if story_pool else []
            if not stories:
                # fallback: build tiny pseudo-story from vocab
                pseudo = {
                    "id": None,
                    "title_vi": "Bài đọc ngắn",
                    "chinese_text": " ".join([v.get("simplified", "") for v in _pick_unique(vocab_pool, 6, key="id") if v.get("simplified")]),
                }
                stories = [pseudo]
            for _ in range(count):
                story = random.choice(stories)
                q = _generate_reading_mcq_from_story(story)
                # options: correct title + 3 random titles
                titles = [s.get("title_vi") or "Chủ đề" for s in _shuffle_copy(stories)]
                titles = _uniq([t for t in titles if t and t != q["correct_answer"]])
                distract = titles[:3]
                options = distract + [q["correct_answer"]]
                options = _uniq([o for o in options if o])
                while len(options) < 4:
                    options.append(f"(nhiễu {len(options)+1})")
                random.shuffle(options)
                q["options"] = options[:4]
                q["answer_index"] = q["options"].index(q["correct_answer"]) if q["correct_answer"] in q["options"] else 0
                questions.append(q)

        elif qtype == "cloze_paragraph":
            stories = story_pool[:] if story_pool else []
            for _ in range(count):
                if not stories:
                    break
                story = random.choice(stories)
                q = _generate_cloze_paragraph(conn, story, vocab_pool, cfg.distractor_strategy, cfg.distractor_count)
                if q:
                    questions.append(q)

        elif qtype == "argument_choice":
            # MVP: treat like reading_mcq (topic selection)
            stories = story_pool[:] if story_pool else []
            if not stories:
                continue
            for _ in range(count):
                story = random.choice(stories)
                q = _generate_reading_mcq_from_story(story)
                q["type"] = "argument_choice"
                titles = [s.get("title_vi") or "Chủ đề" for s in _shuffle_copy(stories)]
                titles = _uniq([t for t in titles if t and t != q["correct_answer"]])
                options = titles[:3] + [q["correct_answer"]]
                options = _uniq([o for o in options if o])
                while len(options) < 4:
                    options.append(f"(nhiễu {len(options)+1})")
                random.shuffle(options)
                q["options"] = options[:4]
                q["answer_index"] = q["options"].index(q["correct_answer"]) if q["correct_answer"] in q["options"] else 0
                q["prompt"] = "Chọn phương án thể hiện ý chính/luận điểm đúng theo đoạn đọc:"
                questions.append(q)

        else:
            # Unknown type -> skip
            continue

    # If template mix didn't reach desired_total, fill with meaning_choice
    if len(questions) < desired_total and vocab_pool:
        need = desired_total - len(questions)
        extra = _pick_unique(vocab_pool, need, key="id")
        for v in extra:
            questions.append(_generate_meaning_choice(conn, v, cfg.distractor_strategy, cfg.distractor_count, pool_meanings=meanings_in_lesson))

    random.shuffle(questions)
    questions = questions[:desired_total]

    return {
        "quiz_template": {
            "id": tpl.id,
            "name": tpl.name,
            "quiz_type": tpl.quiz_type,
            "hsk_level": tpl.hsk_level,
            "category": tpl.category,
        },
        "config": {
            "scope": scope,
            "lesson_id": lesson_id,
            "unit_id": unit_id,
            "lesson_ids": lesson_ids,
            "review_mix_ratio": 0.2,
            "review_vocab_ids": review_vocab_ids,
            "review_grammar_ids": review_grammar_ids,
        },
        "questions": questions,
    }

# --- SRS update helpers (used on submit) ---

def srs_update_vocab(conn, user_id: int, vocabulary_id: int, correct: bool) -> None:
    """
    Basic SM-2-ish update:
      - Correct: increase repetitions, interval; keep ease_factor >= 1.3
      - Wrong: repetitions reset, interval small
    """
    cur = conn.cursor()
    today = date.today()

    cur.execute("""
        SELECT id, ease_factor, interval_days, repetitions, total_reviews, correct_reviews
        FROM user_vocabulary_srs
        WHERE user_id = ? AND vocabulary_id = ?
        LIMIT 1
    """, (user_id, vocabulary_id))
    row = cur.fetchone()

    if row:
        rec_id = row["id"]
        ef = float(row["ease_factor"] or 2.5)
        interval = int(row["interval_days"] or 0)
        reps = int(row["repetitions"] or 0)
        total = int(row["total_reviews"] or 0) + 1
        corr = int(row["correct_reviews"] or 0) + (1 if correct else 0)

        if correct:
            reps += 1
            if reps == 1:
                interval = 1
            elif reps == 2:
                interval = 3
            else:
                interval = max(3, int(round(interval * ef)))
            ef = max(1.3, ef + 0.05)
            stage = "review"
        else:
            reps = 0
            interval = 1
            ef = max(1.3, ef - 0.20)
            stage = "relearn"

        next_date = (today + timedelta(days=interval)).isoformat()
        cur.execute("""
            UPDATE user_vocabulary_srs
            SET ease_factor = ?, interval_days = ?, repetitions = ?,
                next_review_date = ?, last_review_date = ?, stage = ?,
                total_reviews = ?, correct_reviews = ?
            WHERE id = ?
        """, (ef, interval, reps, next_date, today.isoformat(), stage, total, corr, rec_id))
    else:
        interval = 1 if not correct else 1
        ef = 2.5 if correct else 2.3
        reps = 1 if correct else 0
        stage = "new" if correct else "relearn"
        next_date = (today + timedelta(days=interval)).isoformat()
        cur.execute("""
            INSERT INTO user_vocabulary_srs (user_id, vocabulary_id, ease_factor, interval_days, repetitions,
                                            next_review_date, last_review_date, stage, total_reviews, correct_reviews)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, vocabulary_id, ef, interval, reps, next_date, today.isoformat(), stage, 1, 1 if correct else 0))

def error_profile_bump(conn, user_id: int, *, vocabulary_id: Optional[int] = None, grammar_id: Optional[int] = None,
                       error_type: str = "unknown") -> None:
    cur = conn.cursor()
    cur.execute("""
        SELECT id, error_count
        FROM user_error_profile
        WHERE user_id = ? AND vocabulary_id IS ? AND grammar_id IS ? AND error_type = ?
        LIMIT 1
    """, (user_id, vocabulary_id, grammar_id, error_type))
    row = cur.fetchone()
    if row:
        cur.execute("""
            UPDATE user_error_profile
            SET error_count = error_count + 1, last_error_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (row["id"],))
    else:
        cur.execute("""
            INSERT INTO user_error_profile (user_id, vocabulary_id, grammar_id, error_type, error_count, last_error_at)
            VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
        """, (user_id, vocabulary_id, grammar_id, error_type))


def _fetch_vocab_by_ids(conn, vocab_ids: List[int]) -> List[Dict[str, Any]]:
    if not vocab_ids:
        return []
    cur = conn.cursor()
    placeholders = ",".join(["?"] * len(vocab_ids))
    cur.execute(f"""
        SELECT id, simplified, traditional, pinyin, vietnamese_meaning, word_type, image_url, audio_url,
               hsk_level, hsk_band, category
        FROM vocabulary
        WHERE id IN ({placeholders})
    """, vocab_ids)
    rows = [dict(r) for r in cur.fetchall()]
    # keep order based on ids
    by_id = {r["id"]: r for r in rows}
    ordered = [by_id[i] for i in vocab_ids if i in by_id]
    return ordered

def _fetch_grammar_by_ids(conn, grammar_ids: List[int]) -> List[Dict[str, Any]]:
    if not grammar_ids:
        return []
    cur = conn.cursor()
    placeholders = ",".join(["?"] * len(grammar_ids))
    cur.execute(f"""
        SELECT id, code, name_vi, pattern, explanation_vi, hsk_band, difficulty_level
        FROM grammar_points
        WHERE id IN ({placeholders})
    """, grammar_ids)
    rows = [dict(r) for r in cur.fetchall()]
    by_id = {r["id"]: r for r in rows}
    return [by_id[i] for i in grammar_ids if i in by_id]

def generate_srs_review_quiz(conn, *, user_id: int = 1, question_count: int = 12) -> Dict[str, Any]:
    """Create a standalone review quiz from due SRS + error_profile items."""
    question_count = int(question_count or 12)
    question_count = max(5, min(40, question_count))

    # choose pools
    vocab_limit = max(4, int(round(question_count * 0.75)))
    grammar_limit = max(1, question_count - vocab_limit)

    vocab_ids, grammar_ids = _srs_pick_review_items(conn, user_id, vocab_limit=vocab_limit, grammar_limit=grammar_limit)
    vocab_rows = _fetch_vocab_by_ids(conn, vocab_ids)
    grammar_rows = _fetch_grammar_by_ids(conn, grammar_ids)

    # If still short, pad vocab with frequent HSK 1-3
    if len(vocab_rows) < vocab_limit:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, simplified, traditional, pinyin, vietnamese_meaning, word_type, image_url, audio_url, hsk_level, hsk_band, category
            FROM vocabulary
            WHERE hsk_level IN (1,2,3)
            ORDER BY frequency_rank ASC, id ASC
            LIMIT ?
        """, (vocab_limit * 2,))
        pad = [dict(r) for r in cur.fetchall()]
        seen = {r["id"] for r in vocab_rows}
        for r in pad:
            if r["id"] not in seen:
                vocab_rows.append(r)
                seen.add(r["id"])
            if len(vocab_rows) >= vocab_limit:
                break

    # Mark as review items
    for r in vocab_rows:
        r["_is_review"] = True
    for g in grammar_rows:
        g["_is_review"] = True

    # fetch story pool for sentence_order (optional)
    story_pool = _fetch_micro_stories_for_lessons(conn, [])  # empty => will use fallback later
    # But try to pull from latest stories across HSK 1-3
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT ms.id, ms.title_vi, ms.title_zh, ms.chinese_text, ms.pinyin, ms.vietnamese_text, ms.hsk_level
            FROM micro_stories ms
            WHERE ms.hsk_level IN ('HSK1','HSK2','HSK3','HSK4')
            ORDER BY ms.id DESC
            LIMIT 200
        """)
        story_pool = [dict(r) for r in cur.fetchall()]
    except Exception:
        pass

    questions: List[Dict[str, Any]] = []
    # vocab question mix
    for i, v in enumerate(vocab_rows[:vocab_limit]):
        # rotate types
        if i % 3 == 0:
            questions.append(_generate_meaning_choice(conn, v, "same_hsk_level", 3))
        elif i % 3 == 1:
            questions.append(_generate_listening_choice(conn, v, "same_hsk_level", 3))
        else:
            questions.append(_generate_pinyin_input(v))
        # occasionally add sentence order for variety
        if len(questions) < question_count and (i % 5 == 4):
            questions.append(_generate_sentence_order(conn, v, story_pool=story_pool, vocab_words=[x.get("simplified") for x in vocab_rows]))

        if len(questions) >= question_count:
            break

    # grammar review questions
    for g in grammar_rows:
        if len(questions) >= question_count:
            break
        questions.append(_generate_grammar_choice_fill_blank(conn, g, "same_hsk_band", 3, {"include_explanation": True}))

    
    # PAD_TO_QUESTION_COUNT: ensure we always return exactly question_count items (better UX)
    if len(questions) < question_count:
        # fallback: keep generating meaning_choice from available vocab
        try:
            pool_meanings = [v.get("vietnamese_meaning") for v in vocab_pool if v.get("vietnamese_meaning")]
            fallback_vocab = [v for v in vocab_pool if v.get("vietnamese_meaning")]
            i = 0
            while len(questions) < question_count and fallback_vocab:
                v = fallback_vocab[i % len(fallback_vocab)]
                questions.append(_generate_meaning_choice(conn, v, cfg.distractor_strategy, cfg.distractor_count, pool_meanings=pool_meanings))
                i += 1
        except Exception:
            pass

    # trim
    questions = questions[:question_count]

    quiz_template = {
        "id": None,
        "name": "SRS Review",
        "quiz_type": "srs_review",
        "question_count": question_count,
        "category": "review",
        "hsk_level": None,
    }
    config = {
        "source": {"type": "srs_review"},
        "question_mix": [{"type": "meaning_choice"}, {"type": "listening_choice"}, {"type": "pinyin_input"}, {"type": "sentence_order"}, {"type": "grammar_choice"}],
        "review_ratio": 1.0,
    }
    return {"quiz_template": quiz_template, "config": config, "questions": questions}
    # Fallback: for practice templates without lesson_ids, still provide "câu thật" pool
    prefer_story = bool((cfg.question_type_configs or {}).get("sentence_order", {}).get("prefer_story_sentences"))
    prefer_story = prefer_story or bool((cfg.question_type_configs or {}).get("grammar_choice", {}).get("use_story_sentences"))
    if (not story_sentences) and prefer_story:
        story_sentences = _fetch_random_sentences(conn, limit=180)


