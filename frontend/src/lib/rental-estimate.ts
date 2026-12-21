export type EstimateInput = { rent: number; deposit: number; electricity: number; water: number; maintenance: number; moving: number; budget: number };
export function estimateRental(input: EstimateInput) {
  const amount = (n: number) => Number.isFinite(n) ? Math.min(10_000_000, Math.max(0,n)) : 0;
  const rent=amount(input.rent), utilities=amount(input.electricity)+amount(input.water)+amount(input.maintenance);
  const monthly=rent+utilities;
  const initial=monthly+amount(input.deposit)+amount(input.moving);
  const budget=amount(input.budget);
  return {monthly,initial,utilities,maxSearchRent:Math.max(0,Math.floor(budget-utilities)),overBudget:budget>0&&monthly>budget};
}
export function listingCompleteness(input: {title:string;description:string;neighborhood:string;landmark:string;rentAmount:string;securityDeposit:string;photos:number;amenities:Record<string,boolean>}) {
  const checks=[
    {key:"title",done:input.title.trim().length>=3},
    {key:"description",done:input.description.trim().length>=30},
    {key:"location",done:Boolean(input.neighborhood&&input.landmark.trim())},
    {key:"price",done:input.rentAmount!==""&&Number(input.rentAmount)>0&&input.securityDeposit!==""&&Number(input.securityDeposit)>=0},
    {key:"photos",done:input.photos>0},
    {key:"amenities",done:Object.keys(input.amenities).length>0},
  ];
  return {score:Math.round(checks.filter(c=>c.done).length/checks.length*100),checks};
}
