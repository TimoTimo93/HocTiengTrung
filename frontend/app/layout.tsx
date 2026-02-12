import "./globals.css";
import Link from "next/link";
import AuthBootstrap from "@/components/AuthBootstrap";

const navPrimary = [
  { href: "/", label: "Trang chủ" },
  { href: "/coach", label: "Coach" },
  { href: "/roadmap", label: "Lộ trình" },
  { href: "/practice", label: "Luyện tập" },
  { href: "/vocab", label: "Từ vựng" },
  { href: "/dictionary", label: "Từ điển" },
  { href: "/community", label: "Cộng đồng" },
];

const navMore = [
  { href: "/daily", label: "Daily" },
  { href: "/vocab/favorites", label: "Đã lưu" },
  { href: "/goals", label: "Mục tiêu" },
  { href: "/arena", label: "Arena" },
  { href: "/achievements", label: "Thành tích" },
  { href: "/settings", label: "Cài đặt" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body className="min-h-screen gradient-bg">
        <AuthBootstrap />
        <header className="sticky top-0 z-50 border-b border-slate-200/70 bg-white/70 backdrop-blur">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
            <Link href="/" className="flex items-center gap-2">
              <div className="h-9 w-9 rounded-2xl bg-slate-900 text-white grid place-items-center shadow-soft">
                中
              </div>
              <div className="leading-tight">
                <div className="font-semibold">HSK Duolingo-style</div>
                <div className="text-xs text-slate-500">HSK 1–9 • ngành nghề • SRS</div>
              </div>
            </Link>

            <nav className="hidden gap-1 md:flex">
              {navPrimary.map((n) => (
                <Link
                  key={n.href}
                  href={n.href}
                  className="rounded-full px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
                >
                  {n.label}
                </Link>
              ))}
            </nav>


            <details className="hidden md:block relative">
              <summary className="list-none cursor-pointer rounded-full px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100">
                Thêm ▾
              </summary>
              <div className="absolute right-0 mt-2 w-56 rounded-2xl border border-slate-200 bg-white shadow-soft overflow-hidden">
                {navMore.map((n) => (
                  <Link
                    key={n.href}
                    href={n.href}
                    className="block px-4 py-3 text-sm text-slate-700 hover:bg-slate-50 border-b border-slate-100 last:border-b-0"
                  >
                    {n.label}
                  </Link>
                ))}

                <div className="px-4 py-2 text-xs uppercase tracking-wide text-slate-400">Khác</div>
                {navMore.map((n) => (
                  <Link
                    key={n.href}
                    href={n.href}
                    className="block px-4 py-3 text-sm text-slate-700 hover:bg-slate-50 border-b border-slate-100 last:border-b-0"
                  >
                    {n.label}
                  </Link>
                ))}
              </div>
            </details>


            <details className="md:hidden relative">
              <summary className="list-none cursor-pointer rounded-full border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
                Menu
              </summary>
              <div className="absolute right-0 mt-2 w-64 rounded-2xl border border-slate-200 bg-white shadow-soft overflow-hidden">
                {navPrimary.map((n) => (
                  <Link
                    key={n.href}
                    href={n.href}
                    className="block px-4 py-3 text-sm text-slate-700 hover:bg-slate-50 border-b border-slate-100 last:border-b-0"
                  >
                    {n.label}
                  </Link>
                ))}
              </div>
            </details>


            <div className="flex items-center gap-2">
              <Link
                href="/practice"
                className="rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white shadow-soft hover:opacity-95"
              >
                Bắt đầu học
              </Link>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-6xl px-4 py-8">{children}</main>

        <footer className="border-t border-slate-200/70 bg-white/70">
          <div className="mx-auto max-w-6xl px-4 py-6 text-sm text-slate-500">
            © {new Date().getFullYear()} Chinese HSK Platform • Built for speed & joy.
          </div>
        </footer>
      </body>
    </html>
  );
}