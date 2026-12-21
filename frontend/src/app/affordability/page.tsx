import type { Metadata } from "next";
import { RentalAffordability } from "@/components/RentalAffordability";
export const metadata:Metadata={title:"Rental affordability calculator",description:"Estimate monthly rental and moving costs before choosing a home in Rayachoti.",alternates:{canonical:"/affordability"}};
export default function Page(){return <div className="mx-auto max-w-3xl"><RentalAffordability/></div>}
