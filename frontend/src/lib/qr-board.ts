/** A reusable A4 To-Let board. The QR encodes only the permanent public URL. */
export type BoardLanguage = "en" | "te" | "both";
const W = 2480, H = 3508;
const GREEN = "#064e3b", FONT = "'Noto Sans Telugu','Nirmala UI','Gautami',Arial,sans-serif";
export function qrPath(matrix: boolean[][]) {
  return matrix.flatMap((row,y)=>row.map((v,x)=>v?`M${x} ${y}h1v1h-1z`:"")).join("");
}
type Line = {text:string;y:number;size:number;weight:number;color:string};
function layout(url: string, language: BoardLanguage): Line[] {
  const u = new URL(url);
  if (!["http:","https:"].includes(u.protocol) || u.username || u.password) throw new Error("Invalid public property URL.");
  const lines: Line[] = [];
  const add = (text:string,y:number,size:number,weight=700,color=GREEN) => lines.push({text,y,size,weight,color});
  add(language==="te"?"అద్దెకు":"TO LET", 330, 260, 900);
  if (language==="both") add("అద్దెకు", 565, 165, 800);
  add("RAYACHOTI RENTALS", 720, 105, 800);
  add(language==="te"?"అందుబాటు తెలుసుకోవడానికి స్కాన్ చేయండి":"Scan to check current availability", 2630, 85);
  if (language==="both") add("అందుబాటు తెలుసుకోవడానికి స్కాన్ చేయండి", 2780, 85);
  add(u.host, 2940, 85, 700);
  add(u.pathname + u.search + u.hash, 3050, 65, 400);
  add("Operated by Bala Tech IT Solutions", 3310, 72, 600);
  return lines;
}
function qrGeometry(matrix: boolean[][]) {
  if (!matrix.length || matrix.length>200 || matrix.some(row=>row.length!==matrix.length)) throw new Error("Invalid QR matrix.");
  const scale=Math.floor(1720/matrix.length), size=matrix.length*scale;
  return {scale,size,x:Math.floor((W-size)/2),y:820+Math.floor((1720-size)/2)};
}
const xml=(s:string)=>s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&apos;");
export function boardSvg(matrix:boolean[][],url:string,language:BoardLanguage) {
  const {scale,x,y}=qrGeometry(matrix);
  const text=layout(url,language).map(l=>`<text x="1240" y="${l.y}" text-anchor="middle" font-size="${Math.min(l.size, Math.floor(2200/Math.max(1,[...l.text].length)*1.25))}" font-weight="${l.weight}" fill="${l.color}">${xml(l.text)}</text>`).join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 ${W} ${H}"><rect width="${W}" height="${H}" fill="white"/><rect x="65" y="65" width="2350" height="3378" rx="46" fill="none" stroke="${GREEN}" stroke-width="20"/><g font-family="${xml(FONT)}">${text}</g><g transform="translate(${x} ${y}) scale(${scale})" shape-rendering="crispEdges"><path fill="#000" d="${qrPath(matrix)}"/></g></svg>`;
}
export async function boardCanvas(matrix:boolean[][],url:string,language:BoardLanguage) {
  await document.fonts.ready;
  const canvas=document.createElement("canvas");canvas.width=W;canvas.height=H;
  const ctx=canvas.getContext("2d");
  if(!ctx)throw new Error("Image rendering is unavailable.");
  ctx.fillStyle="#fff";ctx.fillRect(0,0,W,H);ctx.strokeStyle=GREEN;ctx.lineWidth=20;ctx.strokeRect(65,65,2350,3378);
  ctx.textAlign="center";ctx.textBaseline="alphabetic";
  for(const line of layout(url,language)){
    let size=line.size;ctx.font=`${line.weight} ${size}px ${FONT}`;
    while(ctx.measureText(line.text).width>2200&&size>20){size-=4;ctx.font=`${line.weight} ${size}px ${FONT}`;}
    ctx.fillStyle=line.color;ctx.fillText(line.text,W/2,line.y,2200);
  }
  const {scale,x,y}=qrGeometry(matrix);
  ctx.fillStyle="#000";matrix.forEach((row,i)=>row.forEach((v,j)=>{if(v)ctx.fillRect(x+j*scale,y+i*scale,scale,scale);}));
  return canvas;
}
export function canvasBlob(canvas: HTMLCanvasElement,type:string,quality?:number) {
  return new Promise<Blob>((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(new Error("Image export failed.")),type,quality));
}
/** A standards-compatible, single-page A4 PDF with a high-resolution embedded image. */
export async function boardPdf(canvas:HTMLCanvasElement) {
  const jpeg=new Uint8Array(await (await canvasBlob(canvas,"image/jpeg",0.98)).arrayBuffer());
  const encoder=new TextEncoder(),chunks:Uint8Array[]=[];const offsets=[0];let length=0;
  const append=(value:string|Uint8Array)=>{const bytes=typeof value==="string"?encoder.encode(value):value;chunks.push(bytes);length+=bytes.length;};
  const object=(n:number,value:string)=>{offsets[n]=length;append(`${n} 0 obj\n${value}\nendobj\n`);};
  append("%PDF-1.4\n");
  object(1,"<< /Type /Catalog /Pages 2 0 R >>");
  object(2,"<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
  object(3,"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>");
  offsets[4]=length;
  append(`4 0 obj\n<< /Type /XObject /Subtype /Image /Width ${canvas.width} /Height ${canvas.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`);
  append(jpeg);append("\nendstream\nendobj\n");
  const stream="q\n595.28 0 0 841.89 0 0 cm\n/Im0 Do\nQ\n";
  object(5,`<< /Length ${encoder.encode(stream).length} >>\nstream\n${stream}endstream`);
  const xref=length;
  append("xref\n0 6\n0000000000 65535 f \n"+offsets.slice(1).map(o=>String(o).padStart(10,"0")+" 00000 n \n").join("")+`trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  const bytes=new Uint8Array(length);let index=0;for(const chunk of chunks){bytes.set(chunk,index);index+=chunk.length;}
  return new Blob([bytes.buffer],{type:"application/pdf"});
}
