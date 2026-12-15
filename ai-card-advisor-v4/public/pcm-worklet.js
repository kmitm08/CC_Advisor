/* Stream microphone PCM16 at 16 kHz in 40 ms frames. Browser input rate may vary. */
class PCMStream extends AudioWorkletProcessor {
  constructor(){super();this.phase=0;this.acc=0;this.count=0;this.samples=new Int16Array(640);this.pos=0;this.peak=0;this.enabled=true;this.port.onmessage=e=>{this.enabled=e.data.enabled!==false;if(!this.enabled){this.pos=0;this.phase=0;this.acc=0;this.count=0;this.peak=0;}};}
  process(inputs,outputs){
    const ch=inputs[0]?.[0];
    if(!ch||!this.enabled)return true;
    for(let i=0;i<ch.length;i++){
      const x=Math.max(-1,Math.min(1,ch[i]));this.acc+=x;this.count++;this.phase+=16000;
      while(this.phase>=sampleRate){
        this.phase-=sampleRate;const s=this.count?this.acc/this.count:x;
        this.samples[this.pos++]=Math.round(s*(s<0?32768:32767));this.peak=Math.max(this.peak,Math.abs(s));this.acc=0;this.count=0;
        if(this.pos===640){const frame=this.samples;this.port.postMessage({pcm:frame.buffer,level:this.peak},[frame.buffer]);this.samples=new Int16Array(640);this.pos=0;this.peak=0;}
      }
    }
    return true;
  }
}
registerProcessor("pcm-stream",PCMStream);
