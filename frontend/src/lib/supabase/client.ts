/**
 * Patshala AI — Supabase Client (Browser)
 *
 * Creates a Supabase client for use in browser/client components.
 * Uses @supabase/ssr for proper cookie handling with Next.js.
 */

import { createBrowserClient } from "@supabase/ssr";

export function createClient() {
  return createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
  );
}
