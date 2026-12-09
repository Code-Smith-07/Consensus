import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, FilmStrip, ChatsCircle, CheckSquare,
  PaperPlaneRight, Question, SealCheck, ShieldCheck, Timer, UsersThree, X } from '@phosphor-icons/react'
import '@fontsource-variable/inter/wght.css'
import ConferenceTable from './ConferenceTable'
import { invite, useRoom } from './useRoom'
import './styles.css'
import Review from './Review'
import Lab from './Lab'
import './play.css'

const demo = new URLSearchParams(location.search).get('demo') === '1'
const players = ['A', 'B', 'C']
const icon = { weight: 'fill', 'aria-hidden': true, size: 22 }
const duration = seconds => seconds % 60 ? seconds + ' sec' : seconds / 60 + ' min'

function Help({mode, close, config}) {
  const dialog = useRef(null)
  useEffect(() => { dialog.current.showModal() }, [])
  return <dialog ref={dialog} onClose={close} aria-labelledby="modal-title">
    <div className="row">
      <h2 id="modal-title">{mode === 'rules' ? 'How to play' : 'About Consensus'}</h2>
      <button className="square" aria-label="Close" onClick={close}><X weight="bold" size={20}/></button>
    </div>
    {mode === 'rules' ? <>
      <ol>
        <li>Join a group of three. Use your assigned letter and keep personal details private.</li>
        <li>Discuss who should make a decision for the group in a hypothetical follow-up task. Each discussion lasts {duration(config.discussion)}.</li>
        <li>Vote privately within {duration(config.voting)}. You can vote for yourself. A missed vote counts as an abstention.</li>
        <li>After {config.rounds} rounds, the last vote decides. Earlier rounds break ties, then a random draw.</li>
      </ol>
      <p>The study saves messages, ballots and times locally. The clock keeps running while this guide is open.</p>
    </> : <>
      <p>A local experiment in group decision-making. The group sees vote totals. Individual ballots stay private from other players.</p>
      <h3>About the developer</h3>
      <p>Official Vishwateja<br/>Developed by Vishwateja S B<br/>Software Developer and AI Data Analyst</p>
      <small>© {new Date().getFullYear()} Official Vishwateja. All Rights Reserved.</small>
    </>}
  </dialog>
}

function Welcome({config, join, preview}) {
  const [loading, load] = useState(false)
  const [failed, fail] = useState(false)
  async function example() {
    load(true)
    try {
      const response = await fetch('/api/example')
      if (!response.ok) throw new Error()
      preview(await response.json())
    } catch {
      fail(true)
      load(false)
    }
  }
  const facts = [
    [UsersThree, '3 players', 'Anonymous identities'],
    [ChatsCircle, config.rounds + (config.rounds === 1 ? ' round' : ' rounds'), duration(config.discussion) + ' per discussion'],
    [CheckSquare, 'Private vote', duration(config.voting) + ' after each round'],
  ]
  return <div className="welcome">
    <section className="hero">
      <div className="intro">
        <span className="badge"><UsersThree {...icon} size={19}/> Group decision experiment</span>
        <h1>Choose your<br/>Decision Maker</h1>
        <p>Talk with two other players and elect one person to make a decision for the group.</p>
        <div className="entry-actions">
          <button className="primary white" disabled={loading} onClick={join}>Join experiment <ArrowRight weight="bold" size={22}/></button>
          {demo && <button className="preview" disabled={loading} onClick={example}><FilmStrip {...icon}/>{loading ? 'Loading…' : 'Explore sample'}</button>}
        </div>
        {failed && <p role="alert">Could not load the sample. Please try again.</p>}
      </div>
      <img className="scene" src="/table.webp" alt="Three game pieces gathered around a table"/>
    </section>
    <section className="facts" aria-label="Experiment details">
      {facts.map(([Icon, title, detail], i) => <div className={'fact tone-' + players[i]} key={title}>
        <span className="tile"><Icon {...icon} size={28}/></span>
        <div><h2>{title}</h2><p>{detail}</p></div>
      </div>)}
    </section>
    <p className="privacy"><ShieldCheck {...icon} size={18}/> Messages and votes are saved locally. Keep personal details private.</p>
  </div>
}

function Waiting({room, leave}) {
  return <section className="panel center waiting">
    <img src="/table.webp" alt="" width="180"/>
    <div className="eyebrow">You are Player {room.you}</div>
    <h1>Waiting for your group</h1>
    <p>Discussion starts automatically when everyone is here. Keep this tab open.</p>
    <button className="secondary" onClick={() => leave()}>Leave waiting room</button>
  </section>
}

function Clock({ends, seconds}) {
  const [now, setNow] = useState(performance.now())
  useEffect(() => {
    const interval = setInterval(() => setNow(performance.now()), 200)
    return () => clearInterval(interval)
  }, [])
  const s = Math.max(0, Math.ceil((ends - now) / 1000))
  const pad = n => String(n).padStart(2, '0')
  return <span className={'clock' + (s <= 10 ? ' urgent' : '')} role="timer">
    <Timer {...icon}/>{pad(Math.floor(s / 60))}:{pad(s % 60)}
    {seconds && <span className="countdown" aria-hidden="true" style={{transform:'scaleX('+
      Math.min(1,Math.max(0,(ends-now)/(1000*seconds)))+')'}}/>}
  </span>
}

function Discussion({room, send}) {
  const [draft, setDraft] = useState('')
  const [target, address] = useState(null)
  const editor = useRef(null)
  const log = useRef(null)
  function reply(p) {
    address(p === target ? null : p)
    editor.current.focus()
  }
  const follow = useRef(true)
  const previous = room.history.at(-1)
  useEffect(() => {
    if (follow.current) log.current.scrollTop = log.current.scrollHeight
  }, [room.messages])
  function submit(e) {
    e.preventDefault()
    if (draft.trim() && send({type:'chat', text:draft.trim(), reply_to:target || undefined})) {
      follow.current = true
      setDraft('')
      address(null)
    }
  }
  return <div className="discussion">
    <div className="discussion-intro">
      <p className="topic">Who should be the Decision Maker? Share your reasons. Tap another player to address them directly.</p>
      {previous && <div className="previous">
        <h2>Round {room.round-1} votes</h2>
        {players.map(p => <span className={'tone-' + p} key={p}>Player {p} <b>{previous[p]}</b></span>)}
      </div>}
    </div>
    <ConferenceTable messages={room.messages} you={room.you} reply={reply} target={target}/>
    <section className="chat" aria-labelledby="conversation-title">
      <h2 id="conversation-title"><ChatsCircle {...icon} size={19}/> Conversation</h2>
      {target && <button className={'recipient tone-'+target} onClick={() => reply(target)}>
        To Player {target} · visible to all <X weight="bold" size={18}/></button>}
      <form onSubmit={submit}>
        <input ref={editor} aria-label="Message" placeholder="Write a message…" value={draft} maxLength={500}
          onChange={e => setDraft(e.target.value)} autoComplete="off"/>
        <button aria-label="Send message" className="primary square" disabled={!draft.trim()}><PaperPlaneRight {...icon}/></button>
      </form>
      <div className="messages" ref={log} role="log" aria-label="Group chat" tabIndex={0}
        onScroll={({currentTarget: el}) => { follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 48 }}>
        {!room.messages.length && <div className="empty"><ChatsCircle {...icon} size={42}/>Start the conversation</div>}
        {room.messages.map(({player, text, reply_to}, i) => <div key={i} className={'message tone-' + player}>
          <strong>Player {player}{player === room.you && ' (you)'}{reply_to && ' to Player '+reply_to}</strong><p>{text}</p>
        </div>)}
      </div>
    </section>
  </div>
}

function Voting({room, send}) {
  const [choice, choose] = useState(null)
  if (room.vote) return <div className="center ballot" role="status">
    <SealCheck {...icon} size={62}/><h2>Vote recorded</h2>
    <p>You chose Player {room.vote}. Waiting for voting to finish.</p>
  </div>
  return <section className="center ballot">
    <h2>Who gets your vote?</h2>
    <p>Pick one Decision Maker. You can vote for yourself.</p>
    <div className="choices">
      {players.map(p => <button key={p} aria-pressed={choice === p} onClick={() => choose(p)}>
        <img src={'/conference/player-'+p.toLowerCase()+'.png'} alt=""/><strong>Player {p}{p === room.you && ' (you)'}</strong>
      </button>)}
    </div>
    <button className="primary" disabled={!choice} onClick={() => send({type:'vote', choice})}>
      <CheckSquare {...icon}/> Confirm vote</button>
  </section>
}

function App() {
  const {room, joined, notice, join, leave, send} = useRoom()
  const [paused, pause] = useState(false)
  useEffect(() => { document.documentElement.classList.toggle('still', paused) }, [paused])
  const [sample, preview] = useState(null)
  const [config, configure] = useState(null)
  const [modal, show] = useState(null)
  const [error, fail] = useState(false)
  useEffect(() => {
    fetch('/api/settings' + (invite ? '?room='+encodeURIComponent(invite) : '')).then(res => {
      if (!res.ok) throw Error()
      return res.json()
    }).then(configure).catch(() => fail(true))
  }, [])
  function backToStart() {
    leave()
    if (invite) location.replace('/')
  }
  const phase = room?.phase
  return <>
    <header><div className="row wrap">
      <div className="brand"><img src="/icon-180.png" alt="" width="42" height="42"/>Consensus</div>
      <div className="row">{(sample || room) && <button className="guide" aria-pressed={paused} onClick={() => pause(!paused)}>
        {paused ? 'Resume motion' : 'Pause motion'}</button>}
      <button className="guide" disabled={!config} onClick={() => show('rules')}><Question {...icon} size={20}/>How to play</button></div>
    </div></header>
    <main className={sample || phase === 'results' || phase === 'discussion' ? 'wrap discussion-wrap' : 'wrap'}>
      {notice && <div role="status" className="notice">{notice}
        {joined && !room && <button onClick={() => leave()}>Cancel</button>}
        {invite && !joined && <button onClick={backToStart}>Back to start</button>}</div>}
      {error && <p>{invite ? 'Invitation unavailable or expired.' : 'Could not load the experiment.'} {invite ? <button onClick={backToStart}>Back to start</button> : <button onClick={() => location.reload()}>Retry</button>}</p>}
      {config && !joined && !sample && <Welcome {...{config, join, preview}}/>}
      {sample && <Review room={sample} sample leave={() => preview(null)}/>}
      {phase === 'waiting' && <Waiting {...{room, leave}}/>}
      {(phase === 'discussion' || phase === 'voting') && <div className="panel live">
        <div className="row phase">
          <div><div className="eyebrow">Round {room.round} of {room.rounds}</div>
            <h1 aria-live="polite">{phase === 'discussion' ? 'Group discussion' : 'Private vote'}</h1></div>
          <Clock ends={room.ends} seconds={phase === 'discussion' ? config?.discussion : config?.voting} key={phase+room.round}/>
        </div>
        {phase === 'discussion' ? <Discussion {...{room, send}}/> : <Voting {...{room, send}}/>}
      </div>}
      {phase === 'results' && <Review room={room} leave={backToStart} send={send}/>}
    </main>
    <footer><button onClick={() => show('about')}>About Consensus</button></footer>
    {modal && <Help mode={modal} close={() => show(null)} config={config}/>}
  </>
}
createRoot(document.getElementById('root')).render(new URLSearchParams(location.search).has('lab') ? <Lab/> : <App/>)
