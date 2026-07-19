/**
 * Patshala AI — Auth Hook
 *
 * Custom hook for managing authentication state.
 * Syncs Supabase auth events with Zustand store.
 */

"use client";

import { useEffect } from "react";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/store/auth-store";

export function useAuth() {
  const { user, session, isLoading, isAuthenticated, setSession, setLoading } =
    useAuthStore();
  const supabase = createClient();

  const isMockMode =
    !process.env.NEXT_PUBLIC_SUPABASE_URL ||
    process.env.NEXT_PUBLIC_SUPABASE_URL.includes("your-project");

  useEffect(() => {
    if (isMockMode) {
      const hasMockCookie = typeof document !== "undefined" && document.cookie.includes("patshala-mock-auth=true");
      if (hasMockCookie) {
        const mockUser = {
          id: "00000000-0000-0000-0000-00000000000a",
          email: "developer@patshala.ai",
          user_metadata: { full_name: "Patshala Developer" },
        } as any;
        const mockSession = {
          access_token: "mock-token",
          user: mockUser,
        } as any;
        setSession(mockSession);
      } else {
        setSession(null);
      }
      setLoading(false);
      return;
    }

    // Get initial session
    const getSession = async () => {
      const {
        data: { session },
      } = await supabase.auth.getSession();
      setSession(session);
      setLoading(false);
    };
    getSession();

    // Listen for auth changes
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      setSession(session);
      setLoading(false);
    });

    return () => subscription.unsubscribe();
  }, [supabase, setSession, setLoading, isMockMode]);

  const signOut = async () => {
    if (isMockMode) {
      if (typeof document !== "undefined") {
        document.cookie = "patshala-mock-auth=; path=/; expires=Thu, 01 Jan 1970 00:00:00 UTC;";
      }
    } else {
      await supabase.auth.signOut();
    }
    useAuthStore.getState().reset();
  };

  const getToken = async (): Promise<string | null> => {
    if (isMockMode) {
      const hasMockCookie = typeof document !== "undefined" && document.cookie.includes("patshala-mock-auth=true");
      return hasMockCookie ? "mock-token" : null;
    }
    const {
      data: { session },
    } = await supabase.auth.getSession();
    return session?.access_token ?? null;
  };

  const hasMockCookie = typeof document !== "undefined" && document.cookie.includes("patshala-mock-auth=true");

  return {
    user: (isMockMode && hasMockCookie) ? {
      id: "00000000-0000-0000-0000-00000000000a",
      email: "developer@patshala.ai",
      user_metadata: { full_name: "Patshala Developer" },
    } as any : user,
    session: (isMockMode && hasMockCookie) ? {
      access_token: "mock-token",
      user: {
        id: "00000000-0000-0000-0000-00000000000a",
        email: "developer@patshala.ai",
        user_metadata: { full_name: "Patshala Developer" },
      }
    } as any : session,
    isLoading,
    isAuthenticated: isMockMode ? hasMockCookie : isAuthenticated,
    signOut,
    getToken,
  };
}
