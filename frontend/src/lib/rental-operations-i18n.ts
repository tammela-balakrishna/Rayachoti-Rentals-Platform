const statusTe:Record<string,string>={
 new:"కొత్త విచారణ",contacted:"సంప్రదించారు",visit_scheduled:"సందర్శన నిర్ణయించారు",negotiation:"చర్చలో ఉంది",closed:"మూసివేశారు",converted:"అద్దెకు ఇచ్చారు",
 pending:"పెండింగ్",active:"క్రియాశీలం",declined:"తిరస్కరించారు",withdrawn:"ఉపసంహరించారు",ended:"ముగిసింది",accepted:"అంగీకరించారు",expired:"గడువు ముగిసింది",
 accept:"అంగీకరించండి",decline:"తిరస్కరించండి",withdraw:"ఉపసంహరించండి",end_request:"ముగించడానికి అభ్యర్థన",confirm_end:"ముగింపును నిర్ధారించండి",
 paid:"చెల్లించారు",overdue:"గడువు దాటింది",confirmed:"నిర్ధారించారు",cash:"నగదు",upi:"యూపీఐ",bank_transfer:"బ్యాంకు బదిలీ",other:"ఇతర",
 plumbing:"నీటి పైపులు",electrical:"విద్యుత్",appliance:"పరికరాలు",structure:"భవన నిర్మాణం",normal:"సాధారణం",urgent:"అత్యవసరం",
 open:"తెరిచి ఉంది",acknowledged:"స్వీకరించారు",in_progress:"పని జరుగుతోంది",resolved:"పరిష్కరించారు",comment:"వ్యాఖ్య",updated:"నవీకరించారు",
 incorrect_availability:"తప్పు అందుబాటు వివరాలు",duplicate:"నకిలీ/పునరావృత ప్రకటన",incorrect_rent:"తప్పు అద్దె",misleading_photos:"తప్పుదారి పట్టించే ఫోటోలు",suspicious_payment:"అనుమానాస్పద చెల్లింపు",impersonation:"ఇతరుల పేరుతో ప్రకటన",
 submitted:"సమర్పించారు",reviewing:"పరిశీలనలో",dismissed:"విరమించారు",published:"ప్రచురించారు",rejected:"తిరస్కరించారు"
};
export function rentalStatus(value:string|undefined,lang:"en"|"te"){
 if(!value)return "—";
 return lang==="te"?(statusTe[value]||value.replaceAll("_"," ")):value.replaceAll("_"," ");
}
const errorsTe:Record<string,string>={
 "Record not found.":"రికార్డు కనుగొనబడలేదు.",
 "Invalid request. Check the submitted fields.":"చెల్లని అభ్యర్థన. నమోదు చేసిన వివరాలను తనిఖీ చేయండి.",
 "Only mutually confirmed tenancies have an agreement record.":"ఇరుపక్షాలు నిర్ధారించిన అద్దె ఒప్పందాలకు మాత్రమే పత్రం అందుబాటులో ఉంటుంది.",
 "Resolve the existing tenancy first.":"ముందుగా ప్రస్తుత అద్దె ఒప్పందాన్ని పరిష్కరించండి.",
 "Month is outside the active tenancy.":"ఎంచుకున్న నెల క్రియాశీల అద్దె కాలానికి బయట ఉంది.",
 "Invalid tenancy dates.":"అద్దె తేదీలు చెల్లవు.",
 "Conversation is blocked.":"సంభాషణ బ్లాక్ చేయబడింది.",
 "Recipient is unavailable.":"సందేశం అందుకునే వ్యక్తి అందుబాటులో లేరు.",
 "Invalid payment amount or date.":"చెల్లింపు మొత్తం లేదా తేదీ చెల్లదు.",
 "Only the other party can respond to a pending payment.":"పెండింగ్ చెల్లింపును ఇతర పక్షం మాత్రమే నిర్ధారించగలదు.",
 "Invalid status transition.":"స్థితి మార్పు చెల్లదు.",
 "Accept the current legal policies before continuing.":"కొనసాగించే ముందు ప్రస్తుత విధానాలను అంగీకరించండి.",
 "Too many requests. Try again later.":"చాలా అభ్యర్థనలు వచ్చాయి. తర్వాత మళ్లీ ప్రయత్నించండి.",
 "Listing is no longer available.":"ఈ ప్రకటన ఇక అందుబాటులో లేదు.",
 "Request timed out. Please check your connection and try again.":"అభ్యర్థన గడువు ముగిసింది. కనెక్షన్ తనిఖీ చేసి మళ్లీ ప్రయత్నించండి."
};
export function rentalError(error:unknown,lang:"en"|"te"){
 const detail=error instanceof Error?error.message:typeof error==="string"?error:"Unable to complete request.";
 if(lang==="te")return errorsTe[detail]||"అభ్యర్థన పూర్తి కాలేదు. వివరాలు తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.";
 return detail;
}
