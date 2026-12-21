import type { MetadataRoute } from "next";
export default function manifest():MetadataRoute.Manifest {
 return {id:"/",name:"Rayachoti Rentals",short_name:"Rayachoti Rentals",description:"Find your next rental home or shop in Rayachoti.",start_url:"/",scope:"/",display:"standalone",background_color:"#F5F8F7",theme_color:"#064E3B",lang:"en-IN",icons:[{src:"/brand/pwa-192.png",sizes:"192x192",type:"image/png",purpose:"any"},{src:"/brand/pwa-512.png",sizes:"512x512",type:"image/png",purpose:"any"},{src:"/brand/rayachoti-rentals-app-icon.svg",sizes:"any",type:"image/svg+xml",purpose:"any"}]};
}
