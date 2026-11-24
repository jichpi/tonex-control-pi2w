
/* ==== LIVE WIFI/DSP STATUS (real: pi2w wlan0 + midi port) ==== */
(function(){
async function refreshLive(){
  try{
    const r = await fetch('/api/status', {cache:'no-store'});
    const j = await r.json();
    const set=(id,v)=>{const el=document.getElementById(id); if(el)el.textContent=v;};
    set('wifi-ch-txt','WIFI CH.'+j.chan);
    set('wifi-latency-txt', j.latency+'ms');
    set('wifi-ip-txt', j.ip);
    set('midi-port-txt','MIDI '+j.midi+' • TONEX LIVE');
    const syn=document.getElementById('wifi-sync-txt');
    if(syn){syn.textContent='LIVE';syn.style.color='#00d9a3';}
    const ipEl=document.getElementById('wifi-ip-txt');
    if(ipEl)ipEl.textContent=j.ip;
  }catch(e){
    const syn=document.getElementById('wifi-sync-txt');
    if(syn){syn.textContent='OFFLINE';syn.style.color='#93000a';}
  }
}
refreshLive(); setInterval(refreshLive, 5000);
})();
