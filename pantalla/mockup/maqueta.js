// Maquetas por etapa de Benjamín Figueroa (benjamin/etapas255, a1a9450). Aquí solo se agrega la altura.
// Proyección ortográfica de las caras visibles de cada volumen. Cámara en el primer cuadrante.
export function maqueta(fase, giro=0, altura=0) {
  const angulo = 0.63+giro, c=Math.cos(angulo), s=Math.sin(angulo);
  const punto = (x,y,z) => [200+19*(x*c-z*s),206+8*(x*s+z*c)-(fase==='T2'?14:17)*y].map(n=>n.toFixed(1)).join(',');
  let svg='';
  function cara(color,...puntos) {
    svg+='<polygon fill="'+color+'" points="'+puntos.join(' ')+'"/>';
  }
  const metal=['#406367','#648d90','#a2c2be'], claro=['#739497','#b9d2ce','#e4f1e9'];
  const dorado=['#ad581d','#f69e3a','#ffda82'], oscuro=['#13343c','#21515a','#40747e'];
  function caja(x,y,z,w,h,d,col=metal) {
    const X=x+w,Z=z+d,Y=y+h;
    const a=punto(x,Y,z),b=punto(X,Y,z),e=punto(X,Y,Z),f=punto(x,Y,Z);
    cara(col[0],b,e,punto(X,y,Z),punto(X,y,z));
    cara(col[1],f,e,punto(X,y,Z),punto(x,y,Z));
    cara(col[2],a,b,e,f);
  }
  caja(-6,-.55,-5,12,.55,10,oscuro);
  caja(-5.9,0,-4.9,11.8,.1,9.8,metal);
  caja(-5.5,.1,-4.5,11,.1,9,fase==='T1'?['#74593d','#936f49','#aa8861']:oscuro);
  function arbol(x,z) {
    caja(x,.2,z,.17,1,.17,metal);
    caja(x-.35,.8,z-.35,.87,1.1,.87,['#1c6753','#359370','#67b990']);
    caja(x-.19,1.9,z-.19,.55,.45,.55,['#1c6753','#359370','#67b990']);
  }
  if(fase==='T1'){
    for(let x=-4;x<=4;x+=2)caja(x,.21,-3,.05,.02,6,claro);
    for(let z=-3;z<=3;z+=2)caja(-4,.21,z,8,.02,.05,claro);
    for(const z of [-4,4]){
      for(let x=-5;x<=5;x+=2)caja(x,.2,z,.13,1.2,.13,dorado);
      for(let j=0;j<20;j++)if(z<0||j<8||j>11)caja(-5+j/2,1.05,z,.5,.23,.09,j%2?oscuro:dorado);
    }
    for(const x of [-5,5]){
      for(let z=-2;z<=2;z+=2)caja(x,.2,z,.13,1.2,.13,dorado);
      for(let j=0;j<16;j++)caja(x,1.05,-4+j/2,.09,.23,.5,j%2?oscuro:dorado);
    }
    caja(-4,.2,-3,2.8,1.6,1.5,claro);caja(-3.7,.8,-1.48,1.35,.65,.04,oscuro);
    for(const x of [-.8,.8]){caja(x,.2,4,.36,.55,.36,dorado);caja(x+.05,.75,4,.26,.18,.26,claro);caja(x+.08,.93,4,.2,.25,.2,dorado);}
  } else {
    const listo=fase==='T3',pisos=altura||(listo?7:5);
    if(!listo){
      caja(-4.8,.2,-3,.45,9.5,.45,dorado);
      caja(-5.6,9.4,-3,10,.32,.32,dorado);
      caja(3.8,7.1,-3,.06,2.3,.06,claro);
      caja(3.6,6.9,-3,.44,.26,.26,dorado);
    }
    for(let n=0;n<pisos;n++){
      const y=.21+n*1.23;
      caja(-3.5,y,-2.5,7,.16,5,claro);
      if(listo){
        caja(-3.25,y+.16,-2.25,6.5,1.07,4.5,oscuro);
        for(let j=0;j<6;j++)caja(-3+j*1.02,y+.32,2.26,.76,.68,.05,(j+n)%4?metal:dorado);
        for(let j=0;j<4;j++)caja(3.26,y+.32,-2+j*1.05,.05,.68,.76,(j+n)%5?metal:dorado);
      }else{
        for(const z of [-2,-.1,1.9])for(const x of [-3,-1,1,3])caja(x,y+.16,z,.2,1.07,.2,metal);
        caja(-1,y+.16,-1,1.9,1.07,1.6,metal);
      }
    }
    caja(-3.5,.21+pisos*1.23,-2.5,7,.2,5,claro);
    if(listo){
      caja(-1,9.02,-1,2,.8,1.6,metal);
      caja(-.9,.21,2.25,1.8,.04,2.6,claro);
      for(const x of [-4,-2.6,2.6,4])arbol(x,3.4);
    }else for(let j=0;j<3;j++)caja(-2,.2+j*.21,3.3,3,.19,.7,dorado);
  }
  return svg;
}
