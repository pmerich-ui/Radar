import React from 'react';
import {AbsoluteFill, Composition, Img, Sequence, registerRoot, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
const Slide=({i,duration})=>{
  const frame=useCurrentFrame();
  const {fps}=useVideoConfig();
  const scale=1+0.018*Math.sin(Math.PI*frame/(duration*fps));
  return <AbsoluteFill style={{backgroundColor:'#101820',overflow:'hidden'}}>
    <Img src={staticFile('scene-'+i+'.png')} style={{width:'100%',height:'100%',objectFit:'contain',transform:'scale('+scale+')'}}/>
  </AbsoluteFill>;
};
const Video=({durations,fps})=>{
  let start=0;
  return <AbsoluteFill>{durations.map((duration,i)=>{
    const from=start;start+=duration*fps;
    return <Sequence key={i} from={from} durationInFrames={duration*fps}><Slide i={i} duration={duration}/></Sequence>;
  })}</AbsoluteFill>;
};
registerRoot(()=> <Composition id="DealRadar" component={Video} width={1080} height={1920}
  fps={24} durationInFrames={360} defaultProps={{durations:[3,4,5,3],fps:24}}
  calculateMetadata={({props})=>({durationInFrames:props.durations.reduce((a,b)=>a+b,0)*props.fps,fps:props.fps})}/>);
