// CV03 event matching, research only. Sorted unique session indices per symbol/state/split.
// Reference labels must be independently defined; no forward returns as labels.
// Match earliest unused alert in [event,event+window]. Early alerts are false positives.
// Exclude right-censored reference events before calling; report excluded counts separately.
export const match = (events,alerts,w)=>{let used=new Set(),delays=[];for(const e of events){const i=alerts.findIndex((a,i)=>!used.has(i)&&a>=e&&a<=e+w);if(i>=0){used.add(i);delays.push(alerts[i]-e)}}return {tp:used.size,fp:alerts.length-used.size,fn:events.length-used.size,delays}};
const tests = [[[1,10,20],[1,12,40],3,{"tp":2,"fp":1,"fn":1,"delays":[0,2]}],[[1,2],[2],3,{"tp":1,"fp":0,"fn":1,"delays":[1]}],[[5],[4],3,{"tp":0,"fp":1,"fn":1,"delays":[]}]];
for (const [e,a,w,x] of tests) {
 if (JSON.stringify(match(e,a,w))!==JSON.stringify(x)) throw Error("failed");
}
console.log("3/3 synthetic matching tests passed");
