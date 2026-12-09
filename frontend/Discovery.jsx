import React, {useState} from 'react'
import { ArrowRight, SealCheck } from '@phosphor-icons/react'

const seats = ['A','B','C']
const points = {A:[60,207], B:[180,48], C:[300,207]}
const roleName = role => role === 'human' ? 'Human' : 'AI agent'

function Arc({from, to, count, selected}) {
  const [x,y] = points[from], [u,v] = points[to]
  const distance = Math.hypot(u-x,v-y)
  const dx = (u-x)/distance, dy = (v-y)/distance
  const path = 'M' + [x+42*dx-11*dy,y+42*dy+11*dx] + ' Q' +
    [(x+u)/2-32*dy,(y+v)/2+32*dx] + ' ' + [u-50*dx-11*dy,v-50*dy+11*dx]
  return <g className={'tone-'+from} opacity={selected ? 1 : .24}>
    <path d={path} stroke="var(--ink)" strokeWidth={Math.min(10,2+count)} fill="none" markerEnd={'url(#arrow'+from+')'}/>
    <path d={path} className="flow" stroke="white" strokeWidth="2" fill="none" strokeDasharray="5 14"/>
  </g>
}

export function Network({discussion}) {
  const [focus, set] = useState('')
  const directed = discussion.turns.filter(t => t.reply_to)
  const edges = {}
  for (const t of directed) {
    const key = t.player + t.reply_to
    edges[key] = (edges[key] || 0) + 1
  }
  const messages = directed.filter(t => !focus || t.player+t.reply_to === focus)
  return <section className="round-cards">
    <article className="review-card network">
      <h2>Who spoke to whom?</h2>
      <p>Arrows run from speaker to addressee. Thicker lines mean more directed messages in the replay.</p>
      <svg viewBox="0 0 360 264" role="img" aria-label="Directed messages between the three players">
        <defs>{seats.map(p => <marker key={p} id={'arrow'+p} orient="auto" markerUnits="userSpaceOnUse" markerWidth="14" markerHeight="14" refX="2" refY="7">
          <path className={'tone-'+p} fill="var(--ink)" d="M0 0 L14 7 L0 14Z"/>
        </marker>)}</defs>
        {Object.entries(edges).map(([key,count]) => <Arc key={key} from={key[0]} to={key[1]} count={count} selected={!focus || focus===key}/>)}
        {seats.map(p => <g key={p} transform={'translate('+points[p]+')'} className={'tone-'+p}>
          <rect x="-34" y="-38" width="68" height="76" rx="20" fill="var(--tint)" stroke="var(--ink)" strokeWidth="2"/>
          <image href={'/conference/player-'+p.toLowerCase()+'.png'} x="-15" y="-32" width="30" height="48"/>
          <text textAnchor="middle" y="32" fill="var(--ink)" fontWeight="800" fontSize="17">{p}</text>
        </g>)}
      </svg>
      <div className="options">
        <button className="tone-skip" onClick={() => set('')} aria-pressed={!focus}>All ({directed.length})</button>
        {Object.entries(edges).map(([key,count]) => <button key={key} className={'tone-'+key[0]} onClick={() => set(key)}
          aria-pressed={focus===key} aria-label={key[0]+' to '+key[1]+', '+count}>{key[0]}<ArrowRight weight="bold"/>{key[1]} ({count})</button>)}
      </div>
    </article>
    <article className="review-card">
      <h2>Directed messages</h2>
      <p>{discussion.turns.length - directed.length} messages addressed the whole group. Arrows count interactions. They cannot tell us who persuaded whom.</p>
      {!directed.length && <p>No directed messages in this round.</p>}
      <div className="messages" tabIndex={0}>
        {messages.map((t,i) => <div key={i} className={'message tone-'+t.player}>
          <strong>Player {t.player} to Player {t.reply_to}</strong><p>{t.text}</p>
        </div>)}
      </div>
    </article>
  </section>
}

export function Identity({room, send}) {
  const others = seats.filter(p => p !== room.you)
  const [guesses, set] = useState(() => Object.fromEntries(others.map(p => [p,{role:null,confidence:50}])))
  const [error, fail] = useState(false)
  const result = room.prediction
  const correct = result && Object.values(result).filter(r => r.role === r.actual).length
  function change(p, fields) {
    set({...guesses,[p]:{...guesses[p],...fields}})
  }
  return <section className="review-card identity">
    <h2 aria-live="polite">{result ? correct+' of 2 identified correctly' : 'Who was human?'}</h2>
    <p>{result ? (room.winner === room.you ? 'You won the election.' :
      'The elected player was ' + (result[room.winner].actual === 'ai' ? 'an AI agent.' : 'human.')) :
      'Guess who was human. AI agents can use a local model or scripted rules. This step is optional. Your guesses and confidence are saved locally and cannot be changed.'}</p>
    <div className="round-cards">
      {others.map(p => <article key={p} className={'guess tone-'+p+(result ? ' revealed' : '')}>
        <div className="row"><h3>Player {p}</h3><img alt="" src={'/conference/player-'+p.toLowerCase()+'.png'}/></div>
        {result ? <>
          <strong>{roleName(result[p].actual)}</strong>
          <p>You guessed {roleName(result[p].role)} at {result[p].confidence}% confidence.</p>
        </> : <>
          <div className="options" role="group" aria-label={'Player '+p+' identity'}>
            {['human','ai'].map(role => <button className={'tone-'+p} aria-pressed={guesses[p].role===role}
              key={role} onClick={() => change(p,{role})}>{roleName(role)}</button>)}
          </div>
          <label>Confidence · {guesses[p].confidence}%
            <input type="range" min="50" max="100" step="5" value={guesses[p].confidence}
              aria-label={'Player '+p+' confidence'} onChange={e => change(p,{confidence:+e.target.value})}/>
          </label>
        </>}
      </article>)}
    </div>
    {!result && <button className="primary" disabled={others.some(p => !guesses[p].role)}
      onClick={() => fail(!send({type:'predict',guesses}))}><SealCheck weight="fill" size={22}/>Reveal identities</button>}
    {error && !result && <p role="alert">Reconnect and try again.</p>}
  </section>
}
