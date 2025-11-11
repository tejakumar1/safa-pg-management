document.addEventListener('DOMContentLoaded', function(){
  document.querySelectorAll('.fade-in').forEach((el,i)=>{
    el.style.opacity=0; el.style.transform='translateY(8px)';
    setTimeout(()=>{ el.style.transition='opacity 400ms ease, transform 400ms ease'; el.style.opacity=1; el.style.transform='translateY(0)'; }, 100*i);
  });
});