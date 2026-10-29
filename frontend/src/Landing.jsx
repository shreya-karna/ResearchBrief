import { useRef } from 'react'

const BOOKS = [
  { c: '#4263eb', w: 120, h: 160, d: 38, left: '36%', top: '28%', rx: '18deg', ry: '-30deg', rz: '-6deg', dx: '18px', dur: '9s', delay: '0s' },
  { c: '#7c4dff', w: 96, h: 132, d: 30, left: '8%', top: '8%', rx: '28deg', ry: '40deg', rz: '10deg', dx: '-14px', dur: '11s', delay: '-3s' },
  { c: '#0ea5a4', w: 88, h: 120, d: 26, left: '66%', top: '6%', rx: '10deg', ry: '-60deg', rz: '14deg', dx: '20px', dur: '12s', delay: '-6s' },
  { c: '#e0527a', w: 100, h: 136, d: 30, left: '62%', top: '58%', rx: '34deg', ry: '20deg', rz: '-12deg', dx: '-18px', dur: '10s', delay: '-2s' },
  { c: '#f59e0b', w: 80, h: 110, d: 24, left: '6%', top: '56%', rx: '16deg', ry: '-20deg', rz: '8deg', dx: '16px', dur: '13s', delay: '-8s' },
]
const LEAVES = [['26%', '12%', '7s', '0s'], ['78%', '40%', '9s', '-2s'], ['44%', '78%', '8s', '-4s'], ['18%', '40%', '10s', '-6s']]

export default function Landing({ onStart }) {
  const world = useRef()
  const move = e => {
    const r = e.currentTarget.getBoundingClientRect()
    world.current.style.setProperty('--mx', ((e.clientX - r.left) / r.width - 0.5) * 2)
    world.current.style.setProperty('--my', ((e.clientY - r.top) / r.height - 0.5) * 2)
  }
  const reset = () => { world.current.style.setProperty('--mx', 0); world.current.style.setProperty('--my', 0) }
  return (
    <div className="landing">
      <nav><b>ResearchBrief</b><button className="ghost" onClick={onStart}>Open workspace</button></nav>
      <section className="hero">
        <div className="copy">
          <span className="eyebrow">AI report assistant</span>
          <h1>Understand long reports. <em>Verify every answer.</em></h1>
          <p>Upload a PDF and get a structured summary, answers grounded in the document, and page-level evidence you can check against the original text.</p>
          <div className="cta"><button className="primary big" onClick={onStart}>Start analyzing</button></div>
        </div>
        <div className="scene" aria-hidden="true" onPointerMove={move} onPointerLeave={reset}>
          <div className="world" ref={world}>
            {BOOKS.map((b, i) => (
              <div key={i} className="book" style={{ '--c': b.c, '--w': b.w + 'px', '--h': b.h + 'px', '--d': b.d + 'px', '--rx': b.rx, '--ry': b.ry, '--rz': b.rz, '--dx': b.dx, '--dur': b.dur, '--delay': b.delay, left: b.left, top: b.top }}>
                <div className="f"><i /><i /></div><div className="b" /><div className="sp" />
                <div className="pgs" /><div className="tp" /><div className="bt" />
              </div>
            ))}
            {LEAVES.map(([left, top, dur, delay], i) => <span key={i} className="leaf" style={{ left, top, '--dur': dur, '--delay': delay }} />)}
          </div>
          <div className="float f1"><span className="pg">p. 4</span> ✓ found verbatim</div>
          <div className="float f2">“42% cited transport costs…”</div>
        </div>
      </section>
      <section className="steps">
        {[['1', 'Upload', 'PDF text is extracted page by page.'],
          ['2', 'Ask', 'Retrieval finds the relevant passages; the model answers only from them.'],
          ['3', 'Verify', 'Every quote is re-checked against the page and highlighted in context.']].map(([n, t, d]) =>
          <div key={n} className="step"><b>{n}</b><h3>{t}</h3><p>{d}</p></div>)}
      </section>
      <footer>Supports PDF, DOCX and TXT. Answers say when the document lacks evidence.</footer>
    </div>
  )
}
