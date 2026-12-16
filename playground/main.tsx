import React, {useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'

declare const __LAB_TRACING__: boolean

function Lab(){
  const [prompt, edit] = useState('Explain continuous batching in three sentences.')
  const [output, write] = useState('')
  const [limit, cap] = useState(128)
  const [status, set] = useState('Ready')
  const [stats, update] = useState(['—','—','—'])
  const [trace, showTrace] = useState('')
  const controller = useRef<AbortController|null>(null)
  const busy = status === 'Streaming'
  async function run(){
    const abort = new AbortController()
    controller.current = abort
    set('Streaming'); write(''); update(['—','—','—'])
    const tracing = __LAB_TRACING__
    const traceId = tracing ? crypto.randomUUID().replace(/-/g, '') : ''
    showTrace(traceId)
    const headers = new Headers({'Content-Type':'application/json'})
    if (traceId) {
      const parent = crypto.randomUUID().replace(/-/g, '').slice(0,16)
      headers.set('traceparent', '00-'+traceId+'-'+parent+'-01')
    }
    const start = performance.now()
    let first = '', tokens = '—', buffer = ''
    try {
      const response = await fetch('/v1/chat/completions',{
        method:'POST',signal:abort.signal,headers,
        body:JSON.stringify({model:'Qwen/Qwen2.5-1.5B-Instruct',messages:[{role:'user',content:prompt}],
          request_id:traceId ? 'otel-'+traceId : undefined,
          temperature:0,max_tokens:limit,stream:true,stream_options:{include_usage:true}})
      })
      if(!response.ok || !response.body) throw Error('Server returned '+response.status)
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
      while(true){
        const {done,value} = await reader.read()
        if(done) throw Error('Stream ended early')
        const lines = (buffer+value).split('\n')
        buffer = lines.pop()!
        for(const line of lines){
          if(!line.startsWith('data:')) continue
          const data = line.slice(5).trim()
          if(data==='[DONE]'){set('Complete'); return}
          const item = JSON.parse(data)
          if(item.error) throw Error(item.error.message)
          const delta = item.choices?.[0]?.delta?.content
          const elapsed = ((performance.now()-start)/1000).toFixed(2)+' s'
          if(delta){first ||= elapsed; write(previous=>previous+delta)}
          if(item.usage) tokens = String(item.usage.completion_tokens)
          update([first || '—',elapsed,tokens])
        }
      }
    } catch(e){set(abort.signal.aborted?'Stopped':String(e))}
    finally {controller.current=null}
  }
  return <main>
    <header>◈ &nbsp; INFERENCE / QWEN 2.5 · 1.5B <span role="status">{status}</span></header>
    <h1>Inference lab</h1>
    <section>{['First text','Elapsed','Output tokens'].map((label,i)=>
      <div key={label}>{label}<strong>{stats[i]}</strong></div>)}</section>
    <label htmlFor="prompt">Prompt</label>
    <textarea id="prompt" disabled={busy} value={prompt} onChange={e=>edit(e.target.value)}/>
    <footer>Token limit <select disabled={busy} value={limit} onChange={e=>cap(+e.target.value)}>
      {[32,64,128,256,512].map(n=><option key={n}>{n}</option>)}</select>
      <button disabled={!busy&&!prompt.trim()} onClick={()=>busy?controller.current?.abort():run()}>
        {busy?'Stop':'Run prompt ↗'}</button></footer>
    {trace && <p>Trace ID <code style={{overflowWrap:'anywhere'}}>{trace}</code></p>}
    <h2>Response</h2><article>{output || (busy?'Waiting for first text…':'Run a prompt to see streamed output.')}</article>
  </main>
}
createRoot(document.getElementById('root')!).render(<Lab/>)
