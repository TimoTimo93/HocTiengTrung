"use client";

import { useEffect } from "react";
import { API_BASE, setToken } from "@/lib/api";

export default function AuthBootstrap() {
  useEffect(() => {
    if (typeof window === "undefined") return;
    const existing = window.localStorage.getItem("hsk_token");
    if (existing) return;

    (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/guest`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({}),
        });
        if (!res.ok) return;
        const data = await res.json();
        if (data?.token) setToken(data.token);
      } catch {}
    })();
  }, []);

  return null;
}
