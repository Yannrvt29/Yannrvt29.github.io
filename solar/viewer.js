"use strict";
const D = window.SOLAR;
const el = id => document.getElementById(id);
const f = (x, digits=2) => x.toLocaleString("en-CH",{minimumFractionDigits:digits,maximumFractionDigits:digits});
const bytes = Uint8Array.from(atob(D.hourly), c=>c.charCodeAt(0));
const buf = new DataView(bytes.buffer);
const clock = new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Zurich",hour:"2-digit",minute:"2-digit",timeZoneName:"shortOffset"});
let layout="south";
const period=()=>el("year").value+"-"+el("q").value;
function reading(i) {
    return {price:buf.getInt32(i*8,true)/100,
            mw:buf.getUint16(i*8+(layout==="south"?4:6),true)*D.capacity/10000,
            time:clock.format((D.epoch+i*3600)*1000)};
}
function marker(x,y,txt,anchor="middle"){
    return '<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'">'+txt+'</text>';
}
function plotDay(){
    const [start,n]=D.days[el("day").value],hours=Array.from({length:n},(_,i)=>reading(start+i));
    const selected=Math.min(Number(el("hour").value),n-1);
    el("hour").max=n-1;el("hour").value=selected;
    const x=i=>48+680*i/(n-1), gen=v=>108-v*8.6;
    const lo=Math.min(0,...hours.map(d=>d.price)),hi=Math.max(1,...hours.map(d=>d.price));
    const y=v=>207-74*(v-lo)/(hi-lo);
    let chart='<path d="M47 22V108H734 M47 133V207H734" fill="none" stroke="#adbbb4"/>';
    chart+=marker(40,25,"10","end")+marker(40,108,"0","end")+marker(40,140,f(hi,0),"end")+marker(40,207,f(lo,0),"end");
    hours.forEach((v,i)=>{chart+='<rect x="'+(x(i)-5)+'" y="'+gen(v.mw)+'" width="10" height="'+(108-gen(v.mw))+'" fill="#e7a036"/>';});
    if(lo<0)chart+='<path d="M47 '+y(0)+'H734" stroke="#9eaaa5" stroke-dasharray="3 4"/>';
    chart+='<path d="'+hours.map((v,i)=>(i?"L":"M")+x(i)+" "+y(v.price)).join(" ")+'" fill="none" stroke="#086c64" stroke-width="2.8"/>';
    chart+='<path d="M'+x(selected)+' 16V214" stroke="#9a5419" stroke-dasharray="3 3"/><circle cx="'+x(selected)+'" cy="'+y(hours[selected].price)+'" r="4" fill="#086c64"/>';
    for(let i=0;i<n;i+=4)chart+=marker(x(i),232,hours[i].time.slice(0,5));
    el("chart").innerHTML=chart;
    const d=hours[selected];el("hourValue").textContent=d.time+" · "+f(d.mw,2)+" MW · "+f(d.price)+" CHF/MWh";
}
function plotBench(year){
    const periods=[1,2,3,4].map(q=>D.quarters[year+"-Q"+q]);
    const max=Math.max(1,...periods.flatMap(r=>[r[layout].capture,r.reference]))*1.08;
    const y=v=>130-105*v/max;
    let chart='<path d="M38 130H704" stroke="#acb8af"/>'+marker(31,130,"0","end");
    periods.forEach((q,i)=>{
        const x=94+i*165;
        for(const [delta,val,fill] of [[-16,q[layout].capture,"#e7a036"],[16,q.reference,"#4b6a7c"]]){
            chart+='<rect x="'+(x+delta-13)+'" y="'+y(val)+'" width="26" height="'+(130-y(val))+'" fill="'+fill+'"/>';
            chart+=marker(x+delta,y(val)-5,f(val,0));
        } chart+=marker(x,151,"Q"+(i+1));
    });el("bench").innerHTML=chart;
}
function render(){
    const key=period(),q=D.quarters[key],s=q[layout];
    const strike=el("strike").valueAsNumber,cost=el("cost").valueAsNumber;
    const valid=Number.isFinite(strike)&&Number.isFinite(cost)&&cost>=0;
    el("capture").textContent=f(s.capture);el("flat").textContent=f(q.baseload);
    el("be").textContent=valid?f(s.capture-cost):"—";
    const margin=s.spot-s.mwh*(strike+cost);
    el("margin").textContent=valid?f(margin,0):"—";
    const rows=[["Delivered energy",f(s.mwh,1)+" MWh"],["Spot sales",f(s.spot,0)+" CHF"],["Fixed purchase payment",valid?f(-strike*s.mwh,0)+" CHF":"—"],["Variable cost",valid?f(-cost*s.mwh,0)+" CHF":"—"],["Output in negative-price hours",f(100*s.negative_mwh/s.mwh,1)+"%"]];
    el("ledger").innerHTML=rows.map(([k,v])=>"<div><dt>"+k+"</dt><dd>"+v+"</dd></div>").join("");
    const offer=s.trailing_capture===null||!valid?null:s.trailing_capture-cost;
    el("prior").disabled=offer===null;
    el("priorNote").textContent=!valid?"Enter a finite strike and a nonnegative cost.":s.trailing_capture===null?"Three prior matching quarters are available from 2022 onward.":"Indicative "+f(offer)+" CHF/MWh, based on the same quarter in the prior three years, less the selected cost.";
    el("delta").textContent=key+" · plant "+f(s.capture)+" vs national "+f(q.reference)+" CHF/MWh. Difference "+f(s.capture-q.reference)+" CHF/MWh.";
    el("south").setAttribute("aria-pressed",layout==="south");el("east_west").setAttribute("aria-pressed",layout==="east_west");
    plotDay();plotBench(el("year").value);
}
function changePeriod(){
    const key=period(),days=Object.keys(D.days).filter(d=>d.slice(0,4)===key.slice(0,4)&&Math.ceil(Number(d.slice(5,7))/3)===Number(key.at(-1)));
    el("day").min=days[0];el("day").max=days.at(-1);
    if(!days.includes(el("day").value))el("day").value=days[Math.floor(days.length/2)];
    render();
}
for(let year=2019;year<=2023;year++)el("year").add(new Option(year,year));
el("year").value=2023;el("q").value="Q2";el("day").value="2023-06-18";
el("year").onchange=el("q").onchange=changePeriod;
el("day").onchange=()=>{if(el("day").value>=el("day").min&&el("day").value<=el("day").max)plotDay();else changePeriod();};
for(const name of ["south","east_west"])el(name).onclick=()=>{layout=name;render();};
el("strike").oninput=el("cost").oninput=render;el("hour").oninput=plotDay;
el("prior").onclick=()=>{el("strike").value=(D.quarters[period()][layout].trailing_capture-el("cost").valueAsNumber).toFixed(2);render();};
changePeriod();
