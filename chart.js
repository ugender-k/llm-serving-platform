const names={vLLM:'vLLM',transformers:'Transformers',dynamicINT8:'Dynamic INT8'}
const buttons=[...document.querySelectorAll('button')]
function show(button){
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(button===b)))
  const rows=measurements.filter(row=>Number(row.clients)===parseInt(button.textContent))
  document.querySelector('.chart').innerHTML=[
    ['Output tokens / second','output_per_s',8],
    ['Median response time (s)','median_s',14]
  ].map(([title,key,scale])=>'<div><b>'+title+'</b>'+rows.map(row=>
    '<div class="row"><span>'+names[row.engine]+'</span><strong>'+Number(row[key]).toFixed(2)+'</strong></div>'+
    '<div class="track"><i style="width:'+100*row[key]/scale+'%"></i></div>').join('')+'</div>').join('')
}
buttons.forEach(b=>b.onclick=()=>show(b))
show(buttons[0])
document.getElementById('transcript').textContent=responseText
