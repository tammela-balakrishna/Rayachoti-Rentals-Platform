/** Local planning only: fixed appointments are never changed or booked by this module. */
export type VisitStop={property_id:string;title:string;neighborhood:string;lat:number|null;lon:number|null;starts_at:string|null;booking_id:string|null};
const MINUTE=60_000, DURATION=30, BUFFER=10;
export const stopKey=(s:VisitStop)=>s.booking_id||s.property_id;
export const hasPin=(s:VisitStop)=>s.lat!==null&&s.lon!==null;
export function distance(a:VisitStop,b:VisitStop){
  return hasPin(a)&&hasPin(b)?Math.hypot((a.lat!-b.lat!)*111.2,(a.lon!-b.lon!)*107.8):null;
}
export function estimatedMinutes(a:VisitStop,b:VisitStop,speed:number){
  const km=distance(a,b);return km===null?null:Math.ceil(km/speed*60);
}
const day=(ms:number)=>new Date(ms+19800000).toISOString().slice(0,10);
const sameDay=(a:number,b:number)=>day(a)===day(b);
const endOfDay=(ms:number)=>Date.parse(day(ms)+"T18:00:00+05:30");

/** Fill same-day gaps only when nearby stops fit the 30-minute visit and travel buffer. */
export function suggestVisitOrder(stops:VisitStop[],speed:number):VisitStop[]{
  const fixed=stops.filter(s=>s.starts_at).sort((a,b)=>Date.parse(a.starts_at!)-Date.parse(b.starts_at!));
  const pool=stops.filter(s=>!s.starts_at),result:VisitStop[]=[];
  const take=(s:VisitStop)=>pool.splice(pool.indexOf(s),1)[0];
  for(let i=0;i<fixed.length;i++){
    const anchor=fixed[i],next=fixed[i+1];result.push(anchor);
    if(!next)continue;
    let cursor=anchor,time=Date.parse(anchor.starts_at!);const deadline=Date.parse(next.starts_at!);
    if(!sameDay(time,deadline))continue;
    while(pool.length){
      const candidates=pool.flatMap(s=>{
        const a=estimatedMinutes(cursor,s,speed),b=estimatedMinutes(s,next,speed);
        return a===null||b===null||time+(DURATION*2+a+b+BUFFER*2)*MINUTE>deadline?[]:[{s,a,b}];
      }).sort((a,b)=>(a.a+a.b)-(b.a+b.b));
      if(!candidates.length)break;
      const {s,a}=candidates[0];result.push(take(s));time+=(DURATION+a+BUFFER)*MINUTE;cursor=s;
    }
  }
  // Unplaced shortlist items remain suggestions, not appointments.
  while(pool.length){
    const last=result[result.length-1];
    if(last)pool.sort((a,b)=>(distance(last,a)??Infinity)-(distance(last,b)??Infinity));
    result.push(pool.shift()!);
  }
  return result;
}

export type ItineraryRow={suggestedAt:string|null;conflict:boolean;unknownTravel:boolean};
/** Keep clock across intervening unbooked stops; flag a late or unknown approach. */
export function itineraryTimes(stops:VisitStop[],travel:(number|null)[]):ItineraryRow[]{
  let cursor:number|null=null,lastFixed:number|null=null,unknown=false;
  return stops.map((s,i)=>{
    const mins=i===0?0:travel[i-1],arrival:number|null=cursor===null||mins===null?null:cursor+(DURATION+mins+BUFFER)*MINUTE;
    if(i>0&&mins===null&&lastFixed!==null)unknown=true;
    if(s.starts_at){
      const booked=Date.parse(s.starts_at);
      const conflict=(lastFixed!==null&&booked<lastFixed+DURATION*MINUTE)||(arrival!==null&&arrival>booked);
      const unknownTravel=unknown&&lastFixed!==null&&sameDay(lastFixed,booked);
      cursor=booked;lastFixed=booked;unknown=false;
      return {suggestedAt:null,conflict,unknownTravel};
    }
    const suggested=arrival!==null&&lastFixed!==null&&sameDay(arrival,lastFixed)&&arrival+DURATION*MINUTE<=endOfDay(lastFixed)?arrival:null;
    // Preserve a known late arrival internally so a following appointment still gets a conflict warning.
    cursor=arrival;
    return {suggestedAt:suggested===null?null:new Date(suggested).toISOString(),conflict:false,unknownTravel:unknown};
  });
}
