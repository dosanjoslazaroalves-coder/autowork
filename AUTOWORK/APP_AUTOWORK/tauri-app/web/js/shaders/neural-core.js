// An artistic mechanical energy core; amplitude is supplied exclusively by PCM RMS.
export const vertexShader = `
attribute vec2 a_position;
varying vec2 v_position;
void main(){v_position=a_position;gl_Position=vec4(a_position,0.,1.);}`;

export const fragmentShader = `
precision mediump float;
varying vec2 v_position;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_level;
uniform float u_state;
const float PI=3.14159265;
mat2 turn(float a){return mat2(cos(a),-sin(a),sin(a),cos(a));}
float band(float r,float center,float width){return 1.-smoothstep(width,width+.004,abs(r-center));}
float arcPlate(vec2 p,float center,float width,float count,float rotation,float gap){
  float a=atan(p.y,p.x)+rotation;
  float cell=abs(fract(a/(2.*PI)*count+.5)-.5);
  return band(length(p),center,width)*(1.-smoothstep(.5-gap-.02,.5-gap,cell));
}
void main(){
  vec2 p=v_position;
  p.x*=u_resolution.x/u_resolution.y;
  float disconnected=step(6.5,u_state);
  float t=u_time*mix(.13,.035,disconnected);
  float energy=u_level*mix(1.,0.,disconnected);
  float r=length(p),a=atan(p.y,p.x);
  // Moving staggered plates expose a luminous inner chamber; no spherical shell.
  float innerRadius=.19+energy*.026;
  float outerRadius=.46+energy*.045;
  float plate1=arcPlate(p,innerRadius+.07,.052,8.,-t,.07);
  float plate2=arcPlate(p,outerRadius,.055,12.,t*.57,.10);
  float plating=arcPlate(p,.58+energy*.02,.021,24.,-t*.34,.19);
  float bevel1=arcPlate(p,innerRadius+.118,.004,8.,-t,.08);
  float bevel2=arcPlate(p,outerRadius-.051,.004,12.,t*.57,.11);
  float bevel3=arcPlate(p,outerRadius+.053,.003,12.,t*.57,.11);
  float faceted=.27+.20*cos(a+1.2)+.12*sin(a*8.-t*4.);
  float shine=pow(max(0.,cos(a+1.0)),20.);
  float metal=plate1*(faceted+.2)+plate2*(faceted+.08)+plating*.48;
  metal+=shine*(plate1+plate2)*.9+bevel1*.95+bevel2*.85+bevel3*.55;
  float iris=1.-smoothstep(.12+energy*.015,.16+energy*.015,r);
  float chamber=exp(-r*r*58.)*.7;
  float radiance=exp(-r*r*13.)*.13;
  float rings=band(r,.336+energy*.02,.004)*.85+band(r,.363,.0015)*.55;
  rings+=arcPlate(p,.658,.003,3.,t*.27,.08)*.65;
  float ticks=pow(max(0.,cos(a*72.+t*.6)),36.)*band(r,.622,.013)*.65;
  vec2 orbit=turn(.55)*p;
  float orbitR=length(vec2(orbit.x,orbit.y*2.8));
  float orbitLine=band(orbitR,.69,.0018)*.55;
  float radial=pow(max(0.,cos(a*8.-t*8.)),100.)*smoothstep(.35,.4,r)*(1.-smoothstep(.57,.60,r))*.5;
  float pulse=band(r,.37+energy*.15,.009)*energy*.6;
  float value=metal+iris*1.4+chamber+radiance+rings+ticks+orbitLine+radial+pulse;
  value*=mix(1.,.72,disconnected);
  gl_FragColor=vec4(vec3(value),clamp(value,0.,1.));
}`;
