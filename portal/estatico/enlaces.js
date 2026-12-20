// Dos accesos en la barra de arriba. Van fuera de <body>: la aplicación deja inertes los hijos de body al cambiar de sección.
if (self === top) {
  const c = document.createElement('div');
  c.innerHTML = `<style>#bk-acc{position:fixed;top:12px;right:84px;z-index:2147483647;display:flex;gap:8px;font:600 14px/1 system-ui,sans-serif}
#bk-acc a{padding:11px 14px;border-radius:20px;background:#F0A774;color:#141821;text-decoration:none;white-space:nowrap}
#bk-acc a:focus-visible{outline:3px solid #141821;outline-offset:2px}
@media(max-width:700px){#bk-acc{gap:5px;font-size:12px}#bk-acc a{padding:10px}#bk-acc i{display:none}}#bk-acc i{font-style:normal}
@media(max-width:980px){body.mando.noche>header{position:sticky!important;top:0;z-index:45!important;background:#F4F2EE!important;max-height:100dvh;overflow:hidden auto}}
#barra#barra .bk-celu{display:none}@media(max-width:700px){#bk-acc{display:none}#barra#barra .bk-celu{display:flex}}</style>
<nav id="bk-acc" aria-label="Conexiones"><a href="/mis-agentes">Mis agentes</a><a href="/home/archivos"><i>Claude y </i>archivos</a></nav>`;
  document.documentElement.append(c);
  // En el celular los dos accesos van dentro del menú: arriba tapaban el nombre.
  const ponerlos = () => {
    const menu = document.querySelector('#barra'); if (!menu || menu.querySelector('.bk-celu')) return Boolean(menu);
    for (const a of c.querySelectorAll('a')) {
      const b = Object.assign(document.createElement('a'), {className: 'bk-celu', href: a.getAttribute('href'), textContent: a.textContent});
      b.addEventListener('click', e => e.stopPropagation()); menu.append(b);
    }
    return true;
  };
  if (!ponerlos()) { const o = new MutationObserver(() => ponerlos() && o.disconnect()); o.observe(document.documentElement, {childList: true, subtree: true}); }
}
