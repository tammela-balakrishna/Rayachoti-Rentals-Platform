import { createClient } from "@/lib/supabase/client";
export const googleConfigured = Boolean(process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY);
export async function startGoogleLogin() {
  const {error}=await createClient().auth.signInWithOAuth({provider:"google",options:{redirectTo:location.origin+"/auth/callback"}});
  if(error)throw error;
}
export async function exchangeGoogleCode(code:string) {
  const {data,error}=await createClient().auth.exchangeCodeForSession(code);
  if(error||!data.session)throw new Error("Unable to complete sign-in. Please try again.");
  return data.session;
}
