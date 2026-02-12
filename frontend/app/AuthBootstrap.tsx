"use client";

import { useEffect } from "react";
import { apiPost, setToken } from "@/lib/api";

export default function AuthBootstrap() {
  useEffect(() => {
    if (typeof window === "undefined") return;
    const token = window.localStorage.getItem("hsk_token");
    if (token) return;

    (async () => {
      try {
        const res = await apiPost<{ token: string }>("/auth/guest", {});
        if (res?.token) setToken(res.token);
      } catch (e) {
        console.warn("Auth bootstrap failed", e);
      }
    })();
  }, []);

  return null;
}
