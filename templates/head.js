try{var s=JSON.parse(localStorage.getItem("kompass-schrift"));if(typeof s==="number")document.documentElement.style.fontSize=[100,112,125,140,160][Math.max(0,Math.min(4,s))]+"%";}catch(e){}
try{var p=JSON.parse(localStorage.getItem("kompass-profil"));if(p&&p.spiel==="aus")document.documentElement.classList.add("spiel-aus");}catch(e){}
