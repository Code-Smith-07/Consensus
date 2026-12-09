import React, { useEffect, useRef, useState } from 'react'
import { Graph, IdentificationCard, ArrowLeft, ArrowsLeftRight, ChartBar, DownloadSimple, FilmStrip,
  Pause, Play, SkipBack, SkipForward, Trophy } from '@phosphor-icons/react'
import ConferenceTable from './ConferenceTable'
import './review.css'
import { Network, Identity } from './Discovery'

const seats = ['A', 'B', 'C']
const icon = { weight: 'fill', size: 20, 'aria-hidden': true }
const modes = [['results', ChartBar, 'Results'], ['replay', FilmStrip, 'Replay'], ['network', Graph, 'Map'], ['change', ArrowsLeftRight, 'What if?']]
const sum = counts => Object.values(counts).reduce((a,b) => a + b, 0)
const stamp = second => [Math.floor(second / 60), second % 60].map(x => String(x).padStart(2, '0')).join(':')
const label = p => p === 'skip' ? 'Abstention' : 'Player ' + p
const names = players => new Intl.ListFormat('en').format(players.map(label))

function Decision({path, winner}) {
  const last = path.at(-1)
  const draw = last.leaders.length > 1
  return <div className="decision">
    <h2>{winner ? 'How the group decided' : 'Possible outcome'}</h2>
    <ol>
      {path.map(({round, leaders, votes}, i) => <li key={round}>
        <strong>Round {round}</strong>
        <p>{leaders.length === 1
          ? label(leaders[0]) + (i ? ' broke the tie' : ' won') + ' with ' + votes + (votes === 1 ? ' vote.' : ' votes.')
          : names(leaders) + ' tied with ' + votes + (votes === 1 ? ' vote each.' : ' votes each.')}
          {i < path.length - 1 && ' Only the tied players continue to the earlier tally.'}</p>
      </li>)}
      {draw && <li><strong>Random draw</strong><p>{winner ? label(winner) + ' was drawn.' :
        'Any of ' + names(last.leaders) + ' could win. No draw was made.'}</p></li>}
    </ol>
  </div>
}

function Tally({counts}) {
  const skipped = 3 - sum(counts)
  return <div className="score">
    {seats.map(p => <div key={p} className={'tally tone-' + p}>
      <strong>Player {p}</strong>
      <div><div style={{width: counts[p]/3*100 + '%'}}/></div>
      <b>{counts[p]} {counts[p] === 1 ? 'vote' : 'votes'}</b>
    </div>)}
    {skipped > 0 && <p>{skipped} {skipped === 1 ? 'abstention' : 'abstentions'}</p>}
  </div>
}

function exportTotals(room, sample) {
  const rows = room.history.map((votes, i) => [
    sample ? 'fictional' : 'experiment', i+1, ...seats.map(p => room.discussions[i].counts[p]),
    ...seats.map(p => votes[p]), 3 - sum(votes), room.winner, room.reason
  ])
  const csv = ['dataset,round,messages_A,messages_B,messages_C,votes_A,votes_B,votes_C,abstentions,winner,decided_by',
    ...rows.map(row => row.join(','))].join('\r\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8'}))
  link.download = sample ? 'consensus-example.csv' : 'consensus-results.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}

function Summary({room, sample, replay}) {
  return <>
    <div className="round-cards">
      {room.history.map((votes, i) => {
        const counts = room.discussions[i].counts
        return <section className="review-card" key={i}>
          <div className="row">
            <h2>Round {i+1}</h2>
            <button className="secondary" onClick={() => replay(i)} aria-label={'Replay round ' + (i+1)}>
              <Play {...icon} size={15}/>Replay
            </button>
          </div>
          <Tally counts={votes}/>
          <div className="participation">
            <h3>Messages sent</h3>
            {seats.map(p => <span className={'tone-' + p} key={p}>{p} <b>{counts[p]}</b></span>)}
          </div>
        </section>
      })}
    </div>
    <div className="review-card review-info">
      <Decision path={room.path} winner={room.winner}/>
      <div className="export">
        <button className="secondary" onClick={() => exportTotals(room, sample)}><DownloadSimple {...icon}/>Save totals as CSV</button>
        <p>Round totals and outcome only. Messages and individual ballots stay out of the file.</p>
      </div>
    </div>
  </>
}

function Playback({discussion, you}) {
  const {turns, counts} = discussion
  const [index, seek] = useState(0)
  const [playing, play] = useState(false)
  const log = useRef(null)
  const end = turns.length - 1
  useEffect(() => {
    if (!playing) return
    if (index >= end) { play(false); return }
    const timer = setTimeout(() => seek(index + 1), 3000)
    return () => clearTimeout(timer)
  }, [index, playing, end])
  useEffect(() => {
    const box = log.current
    const item = box?.children[index]
    if (item) box.scrollTop = item.offsetTop - (box.clientHeight - item.clientHeight) / 2
  }, [index])
  function jump(i) {
    play(false)
    seek(i)
  }
  if (!turns.length) return <p className="notice">No messages were sent in this round.</p>
  const current = turns[index]
  return <>
    <div className="transport">
      <div className="controls">
        <button className="square" aria-label="Previous message" disabled={index === 0} onClick={() => jump(index-1)}><SkipBack {...icon}/></button>
        <button className="primary square" aria-label={playing ? 'Pause replay' : 'Play replay'} onClick={() => {
          if (index === end) seek(0)
          play(!playing)
        }} disabled={end === 0}>{playing ? <Pause {...icon}/> : <Play {...icon}/>}</button>
        <button className="square" aria-label="Next message" disabled={index === end} onClick={() => jump(index+1)}><SkipForward {...icon}/></button>
      </div>
      <input type="range" min="0" max={end} value={index} disabled={end === 0} aria-label="Message position"
        aria-valuetext={'Message ' + (index+1) + ' of ' + turns.length} onChange={e => jump(Number(e.target.value))}/>
      <strong className={'moment tone-' + current.player} aria-live="polite">
        {stamp(current.second)} · Player {current.player} · {index+1}/{turns.length}
      </strong>
    </div>
    <div className="review-stage">
      <ConferenceTable messages={turns.slice(0, index+1)} you={you}/>
      <section className="chat">
        <h2>Discussion transcript</h2>
        <p>Choose a message to jump to it. Playback advances every three seconds.</p>
        {sum(counts) > turns.length && <p>Showing the last {turns.length} of {sum(counts)} messages.</p>}
        <div className="messages" ref={log}>
          {turns.map(({player, text, second, reply_to}, i) =>
            <button className={'message tone-' + player} key={i} aria-current={i === index ? 'step' : undefined}
              onClick={() => jump(i)}>
              <strong>{stamp(second)} · Player {player}{reply_to && ' to Player '+reply_to}</strong><span>{text}</span>
            </button>)}
        </div>
      </section>
    </div>
  </>
}

function WhatIf({room}) {
  const options = room.alternatives
  const [choice, choose] = useState(options[0])
  const sources = [...new Set(options.map(o => o.source))]
  const last = choice.path.at(-1)
  const title = last.leaders.length > 1 ? 'A draw would decide' :
    label(last.leaders[0]) + (room.winner === last.leaders[0] ? ' would still win' : ' would win')
  return <div className="round-cards">
    <section className="review-card simulator">
      <h2>Change one final ballot</h2>
      <p>Move one vote between totals, or try an abstention. Earlier rounds stay fixed. This simulation leaves the recorded result unchanged.</p>
      <h3>Move one from</h3>
      <div className="options">
        {sources.map(p => <button key={p} className={'tone-' + p} aria-pressed={choice.source === p}
          onClick={() => choose(options.find(o => o.source === p && o.target === choice.target) ||
            options.find(o => o.source === p))}>{label(p)}</button>)}
      </div>
      <h3>Move it to</h3>
      <div className="options">
        {options.filter(o => o.source === choice.source).map(o => <button key={o.target}
          className={'tone-' + o.target} aria-pressed={choice.target === o.target}
          onClick={() => choose(o)}>{label(o.target)}</button>)}
      </div>
      <h3>Recorded final tally</h3>
      <Tally counts={room.history.at(-1)}/>
    </section>
    <section className="review-card simulation" aria-live="polite">
      <div className="eyebrow">Simulation only</div>
      <h2>{title}</h2>
      <Tally counts={choice.counts}/>
      <Decision path={choice.path}/>
    </section>
  </div>
}

export default function Review({room, sample = false, leave, send}) {
  const [mode, setMode] = useState(sample ? 'replay' : 'results')
  const [round, select] = useState(0)
  const tabs = room.prediction === undefined ? modes : [...modes, ['identity', IdentificationCard, 'Identities']]
  const heading = useRef(null)
  useEffect(() => { heading.current.focus() }, [])
  function replay(i) {
    select(i)
    setMode('replay')
    heading.current.focus()
  }
  return <section className="review">
    <div className="review-hero">
      <span className="ribbons" aria-hidden="true">{Array.from({length:32},(_,i) =>
        <i key={i} style={{left:(i*37%100)+'%',animationDelay:(i*17%23)/25+'s'}}/>)}</span>
      <img src={'/conference/player-' + room.winner.toLowerCase() + '.png'} alt=""/>
      <div>
        <div className="eyebrow"><Trophy {...icon}/>{sample ? 'Fictional example' : 'Experiment complete'}</div>
        <h1 tabIndex={-1} ref={heading}>Player {room.winner}{room.you === room.winner && ' (you)'} elected</h1>
        <p>{room.reason === 'Random draw' ? 'A random draw settled the tie.' :
          room.reason === 'Round ' + room.history.length ? 'The final vote decided the election.' : room.reason + ' broke the tie.'}
          {' '}Player {room.winner} is the Decision Maker.</p>
      </div>
      <button className="white" onClick={() => leave()}><ArrowLeft {...icon}/>Back to start</button>
    </div>
    <div className="row review-nav">
      <div className="switcher" role="group" aria-label="Review mode">
        {tabs.map(([key, Icon, name]) => <button key={key} aria-pressed={mode === key}
          onClick={() => setMode(key)}><Icon {...icon}/>{name}</button>)}
      </div>
      {(mode === 'replay' || mode === 'network') && <div className="switcher" role="group" aria-label="Replay round">
        {room.history.map((_, i) => <button key={i} aria-pressed={round === i}
          onClick={() => select(i)}>Round {i+1}</button>)}
      </div>}
    </div>
    {mode === 'results' && room.prediction === null && <div className="row identity-invite">
      <div><h2>Could you tell who was human?</h2><p>Try the optional identity challenge after the election.</p></div>
      <button className="primary" onClick={() => setMode('identity')}><IdentificationCard {...icon}/>Make your guesses</button>
    </div>}
    {mode === 'results' && <Summary {...{room, sample, replay}}/>}
    {mode === 'replay' && <Playback key={round} discussion={room.discussions[round]} you={room.you}/>}
    {mode === 'network' && <Network key={round} discussion={room.discussions[round]}/>}
    {mode === 'identity' && <Identity room={room} send={send}/>}
    {mode === 'change' && <WhatIf room={room}/>}
  </section>
}
