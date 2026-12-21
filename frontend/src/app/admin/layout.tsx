import type { Metadata } from "next";
import { AdminWorkspace } from "@/components/AdminWorkspace";
export const metadata:Metadata={robots:{index:false,follow:false}};
export default function Layout({children}:{children:React.ReactNode}){return <AdminWorkspace>{children}</AdminWorkspace>}
