// Los estados provienen de las mismas etiquetas que anima la oficina.
export function orquestador(oficina, etiquetas, nombres, roles) {
  const red=document.createElement('section');
  red.id='red-agentes';
  red.innerHTML=`<h2>Orquestador de agentes</h2>
    <p>Selecciona un agente para ver su tarea y sus límites.</p>
    <div class="nodos"></div><div class="rol-agente" aria-live="polite"></div>`;
  const alternar=document.createElement('button');
  alternar.id='alternar-red';
  alternar.type='button';
  red.hidden=true;
  alternar.textContent='Ver orquestador';
  alternar.setAttribute('aria-controls',red.id);
  alternar.setAttribute('aria-expanded','false');
  oficina.append(red,alternar);
  alternar.onclick=()=>{
    red.hidden=!red.hidden;
    alternar.setAttribute('aria-expanded',String(!red.hidden));
    alternar.textContent=red.hidden?'Ver orquestador':'Ver oficina';
    for(const sala of oficina.querySelectorAll('.sala')) sala.style.visibility=red.hidden?'':'hidden';
  };
  const nodos=red.querySelector('.nodos'), ficha=red.querySelector('.rol-agente');
  let elegido='orquestador';
  const ids=['caja','financiamiento','contratos','materiales','planificacion','orquestador','supervisor','alba'];
  const botones=ids.map(id=>{
    const b=document.createElement('button');
    b.type='button';
    b.innerHTML=`<span class="cubo-agente" aria-hidden="true">${'<i></i>'.repeat(6)}</span><b>${nombres[id]}</b>`;
    b.onclick=()=>{elegido=id; actualizar();};
    nodos.append(b);
    return b;
  });
  function actualizar(){
    botones.forEach((b,i)=>{
      b.dataset.actividad=etiquetas[ids[i]].dataset.estado;
      b.setAttribute('aria-pressed',String(ids[i]===elegido));
    });
    const estado=etiquetas[elegido].children[1].textContent;
    ficha.textContent=`${nombres[elegido]} · ${estado}. ${roles[elegido].join(' ')}`;
  }
  const cambios=new MutationObserver(actualizar);
  for(const id of ids)cambios.observe(etiquetas[id],{attributes:true,attributeFilter:['data-estado'],childList:true,characterData:true,subtree:true});
  actualizar();
}
