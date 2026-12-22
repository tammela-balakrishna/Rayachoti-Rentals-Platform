import { canvasBlob } from "./qr-board";

export type AgreementRecord = {
  facts: {
    tenancy_id: string; owner_name: string; tenant_name: string; property_title: string;
    property_address: string; monthly_rent_paise: number; deposit_paise: number;
    start_date: string; end_date: string | null; due_day: number; terms: string | null;
    auto_invoice_enabled: boolean; confirmed_at: string | null;
  };
  source: "confirmation_snapshot" | "current_record";
  status: string;
  current_end_date: string | null;
};

const W=1240,H=1754,M=86, WIDTH=W-M*2;
const FONT="'Noto Sans Telugu','Nirmala UI','Gautami',Arial,sans-serif";

/** Chunk-based PDF stream; one JPEG XObject per A4 page. No private data leaves the browser. */
export async function canvasPagesPdf(pages: HTMLCanvasElement[]) {
  if(!pages.length || pages.length>30) throw new Error("Invalid document page count.");
  const encoder=new TextEncoder(),chunks:Uint8Array[]=[],offsets:number[]=[0];
  let length=0;
  const append=(value:string|Uint8Array)=>{const bytes=typeof value==="string"?encoder.encode(value):value;chunks.push(bytes);length+=bytes.length;};
  const obj=(id:number,value:string)=>{offsets[id]=length;append(id+" 0 obj\n"+value+"\nendobj\n");};
  append("%PDF-1.4\n");
  obj(1,"<< /Type /Catalog /Pages 2 0 R >>");
  obj(2,"<< /Type /Pages /Count "+pages.length+" /Kids ["+pages.map((_,i)=>(3+i*3)+" 0 R").join(" ")+"] >>");
  for(const [i,page] of pages.entries()){
    const id=3+i*3,image=id+1,content=id+2;
    const jpeg=new Uint8Array(await (await canvasBlob(page,"image/jpeg",0.94)).arrayBuffer());
    obj(id,"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] /Resources << /XObject << /Im0 "+image+" 0 R >> >> /Contents "+content+" 0 R >>");
    offsets[image]=length;
    append(image+" 0 obj\n<< /Type /XObject /Subtype /Image /Width "+page.width+" /Height "+page.height+" /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length "+jpeg.length+" >>\nstream\n");
    append(jpeg);append("\nendstream\nendobj\n");
    const stream="q\n595.28 0 0 841.89 0 0 cm\n/Im0 Do\nQ\n";
    obj(content,"<< /Length "+encoder.encode(stream).length+" >>\nstream\n"+stream+"endstream");
  }
  const xref=length,count=3+pages.length*3;
  append("xref\n0 "+count+"\n0000000000 65535 f \n"+offsets.slice(1).map(o=>String(o).padStart(10,"0")+" 00000 n \n").join("")+"trailer\n<< /Size "+count+" /Root 1 0 R >>\nstartxref\n"+xref+"\n%%EOF\n");
  const bytes=new Uint8Array(length);let cursor=0;for(const part of chunks){bytes.set(part,cursor);cursor+=part.length;}
  return new Blob([bytes.buffer],{type:"application/pdf"});
}

export async function rentalAgreementPdf(record:AgreementRecord,lang:"en"|"te"){
  await document.fonts.ready;
  const t=(en:string,te:string)=>lang==="te"?te:en;
  const pages:HTMLCanvasElement[]=[];
  const f=record.facts;
  const money=(paise:number)=>new Intl.NumberFormat(lang==="te"?"te-IN":"en-IN",{style:"currency",currency:"INR"}).format(paise/100);
  let ctx:CanvasRenderingContext2D,y=0;
  const newPage=()=>{
    const c=document.createElement("canvas"); c.width=W;c.height=H;
    const context=c.getContext("2d");if(!context)throw new Error("PDF rendering is unavailable.");
    ctx=context;pages.push(c);ctx.fillStyle="#ffffff";ctx.fillRect(0,0,W,H);
    ctx.fillStyle="#064e3b";ctx.fillRect(0,0,W,20);
    ctx.font="700 28px "+FONT;ctx.fillText("RAYACHOTI RENTALS",M,78);
    ctx.font="400 25px "+FONT;ctx.fillStyle="#334155";ctx.fillText(t("Tenancy agreement record","అద్దె ఒప్పంద వివరాల పత్రం"),M,124);
    ctx.strokeStyle="#d1d5db";ctx.beginPath();ctx.moveTo(M,150);ctx.lineTo(W-M,150);ctx.stroke();
    y=196;
  };
  newPage();
  function line(text:string,size=29,weight=400,color="#172033"){
    if(y+size*1.65>H-175)newPage();
    ctx.font=weight+" "+size+"px "+FONT;ctx.fillStyle=color;
    ctx.fillText(text,M,y);y+=size*1.55;
  }
  function wrapped(text:string,size=29,weight=400,color="#172033"){
    ctx.font=weight+" "+size+"px "+FONT;
    for(const para of text.replace(/\r/g,"").split("\n")){
      if(!para.trim()){y+=size*0.6;continue}
      let current="";
      const split=(part:string)=>{
        // Grapheme boundaries preserve Telugu vowel signs when a word must wrap.
        const graphemes=Array.from(new Intl.Segmenter(lang,{granularity:"grapheme"}).segment(part),s=>s.segment);
        for(const ch of graphemes){
          ctx.font=weight+" "+size+"px "+FONT;
          if(current&&ctx.measureText(current+ch).width>WIDTH){line(current,size,weight,color);current="";}
          current+=ch;
        }
      };
      for(const word of para.split(/\s+/)){
        const candidate=current?current+" "+word:word;
        ctx.font=weight+" "+size+"px "+FONT;
        if(ctx.measureText(candidate).width<=WIDTH){current=candidate;continue}
        if(current){line(current,size,weight,color);current="";}
        if(ctx.measureText(word).width>WIDTH)split(word);else current=word;
      }
      if(current)line(current,size,weight,color);
    }
  }
  function row(label:string,value:string){line(label,24,700,"#475569");wrapped(value);y+=13;}
  wrapped(t("For review and signature • Not a signed legal instrument","పరిశీలన మరియు సంతకం కోసం • ఇది సంతకం చేసిన చట్టపరమైన పత్రం కాదు"),25,700,"#92400e");y+=18;
  row(t("Tenancy reference","అద్దె రిఫరెన్స్"),f.tenancy_id);
  row(t("Owner / landlord","యజమాని"),f.owner_name);
  row(t("Tenant","అద్దెదారు"),f.tenant_name);
  row(t("Property and address","ఆస్తి మరియు చిరునామా"),f.property_title+"\n"+f.property_address);
  row(t("Monthly rent / security deposit","నెల అద్దె / డిపాజిట్"),money(f.monthly_rent_paise)+" / "+money(f.deposit_paise));
  row(t("Start date / agreed end date","ప్రారంభ తేదీ / అంగీకరించిన ముగింపు తేదీ"),f.start_date+" / "+(f.end_date||t("Open-ended","నిర్దిష్ట ముగింపు లేదు")));
  row(t("Rent due day","అద్దె చెల్లింపు రోజు"),String(f.due_day));
  row(t("Automatic invoice setting in record","రికార్డులో ఆటోమేటిక్ బిల్లు సెట్టింగ్"),f.auto_invoice_enabled?t("Enabled","ఆన్"):t("Disabled","ఆఫ్"));
  row(t("Tenant confirmation","అద్దెదారు నిర్ధారణ"),f.confirmed_at?new Date(f.confirmed_at).toLocaleString(lang==="te"?"te-IN":"en-IN",{timeZone:"Asia/Kolkata"}):"—");
  row(t("Record source","రికార్డు మూలం"),record.source==="confirmation_snapshot"?t("Snapshot saved at confirmation","నిర్ధారణ సమయంలో సేవ్ చేసిన వివరాలు"):t("Current application record; not a historical snapshot","ప్రస్తుత అప్లికేషన్ రికార్డు; పాత వివరాల స్నాప్‌షాట్ కాదు"));
  if(record.status==="ended"&&record.current_end_date) row(t("Recorded tenancy end","నమోదైన అద్దె ముగింపు"),record.current_end_date);
  line(t("Agreed additional terms","అంగీకరించిన అదనపు నిబంధనలు"),30,700,"#064e3b");
  wrapped(f.terms||t("No additional terms recorded.","అదనపు నిబంధనలు నమోదు కాలేదు."));y+=35;
  if(y>H-420)newPage();
  wrapped(t("Review both parties’ details and terms before signing. Digital confirmation in the platform is not an electronic signature on this document.","సంతకం చేసే ముందు ఇరుపక్షాల వివరాలు, నిబంధనలు పరిశీలించండి. ప్లాట్‌ఫారమ్‌లో నిర్ధారణ ఈ పత్రంపై ఎలక్ట్రానిక్ సంతకం కాదు."),25);
  y+=32;
  line(t("Owner signature: __________________________","యజమాని సంతకం: __________________________"),25);
  line(t("Tenant signature: _________________________","అద్దెదారు సంతకం: _________________________"),25);
  line(t("Date: __________________________","తేదీ: __________________________"),25);
  for(const [i,page] of pages.entries()){
    const c=page.getContext("2d")!;c.strokeStyle="#cbd5e1";c.beginPath();c.moveTo(M,H-125);c.lineTo(W-M,H-125);c.stroke();
    c.font="400 22px "+FONT;c.fillStyle="#475569";c.fillText(t("Private tenancy record","ప్రైవేట్ అద్దె రికార్డు")+"  •  "+(i+1)+" / "+pages.length,M,H-78);
  }
  return canvasPagesPdf(pages);
}

export function downloadAgreement(blob: Blob, id:string) {
  const url=URL.createObjectURL(blob);
  const a=document.createElement("a");a.href=url;a.download="rayachoti-rental-agreement-"+id+".pdf";a.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
