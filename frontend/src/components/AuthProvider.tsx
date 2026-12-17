"use client";
import { createContext, useContext, useEffect, useState, useRef, type ReactNode } from "react";
import { createClient } from "@/lib/supabase/client";
import { getApiBaseUrl } from "@/lib/api";
import type { UserPublic } from "@/lib/types";

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  setAuthSession: (accessToken: string, refreshToken: string, user: UserPublic) => void;
  logout: () => void;
}
const AuthContext = createContext<AuthContextValue | undefined>(undefined);
function clearLegacy() {
  for (const key of ["rr_access_token","rr_refresh_token","rr_user"]) localStorage.removeItem(key);
}
export function AuthProvider({children}:{children:ReactNode}) {
  const [user,setUser] = useState<UserPublic|null>(null);
  const [loading,setLoading] = useState(true);
  const generation = useRef(0);
  useEffect(()=>{
    let active=true;
    let subscription: {unsubscribe:()=>void}|undefined;
    let timer: ReturnType<typeof setTimeout>|undefined;
    async function restore(token:string|null, sdk:boolean) {
      const version=++generation.current;
      if(!token){if(active){setUser(null);setLoading(false);}return;}
      try {
        const res=await fetch(getApiBaseUrl()+"/api/v1/auth/me",{headers:{Authorization:"Bearer "+token},cache:"no-store"});
        const profile=res.ok?await res.json() as UserPublic:null;
        if(!active||version!==generation.current)return;
        if(sdk) clearLegacy();
        else if(res.status===401||res.status===403) clearLegacy();
        setUser(profile);
      }catch{if(active&&version===generation.current)setUser(null);}
      finally{if(active&&version===generation.current)setLoading(false);}
    }
    if(process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY){
      const supabase=createClient();
      subscription=supabase.auth.onAuthStateChange((event,session)=>{
        if(timer)clearTimeout(timer);
        // Avoid awaiting network operations inside the SDK auth callback.
        timer=setTimeout(()=>{
          if(!active)return;
          if(event==="SIGNED_OUT"){clearLegacy();void restore(null,true);}
          else if(session)void restore(session.access_token,true);
          else if(event==="INITIAL_SESSION")void restore(localStorage.getItem("rr_access_token"),false);
        },0);
      }).data.subscription;
    }else void restore(localStorage.getItem("rr_access_token"),false);
    return()=>{active=false;generation.current++;subscription?.unsubscribe();if(timer)clearTimeout(timer);};
  },[]);
  function setAuthSession(accessToken:string,refreshToken:string,profile:UserPublic){
    generation.current++;
    localStorage.setItem("rr_access_token",accessToken);
    localStorage.setItem("rr_refresh_token",refreshToken);
    localStorage.setItem("rr_user",JSON.stringify(profile));
    setUser(profile);setLoading(false);
  }
  function logout(){
    generation.current++;
    clearLegacy();setUser(null);setLoading(false);
    if(process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY){
      void createClient().auth.signOut({scope:"local"}).then(({error})=>{if(error)console.warn("Session sign-out could not be completed.");});
    }
  }
  return <AuthContext.Provider value={{user,loading,setAuthSession,logout}}>{children}</AuthContext.Provider>;
}
export function useAuth(){
  const context=useContext(AuthContext);
  if(!context)throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
