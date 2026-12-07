import React from 'react'

const players = ['A', 'B', 'C']
const pawn = {
  A: '/conference/player-a.png',
  B: '/conference/player-b.png',
  C: '/conference/player-c.png',
}

function Thought({message, speaker, compact = false}) {
  return <div className={'thought tone-' + speaker + (compact ? ' compact-thought' : '')} aria-hidden="true">
    {compact && <strong>Player {speaker}</strong>}
    <p>{message?.text ?? 'Ready'}</p>
  </div>
}

export default function ConferenceTable({messages, you}) {
  const byPlayer = {}
  messages.forEach((message, index) => {
    byPlayer[message.player] = {text: message.text, index}
  })
  const latest = messages.at(-1)
  return <section className="conference" aria-label="Conference table">
    {latest && <Thought key={messages.length + latest.player + latest.text}
      message={latest} speaker={latest.player} compact/>}
    <div className="conference-seats">
      {players.map(player => {
        const message = byPlayer[player]
        const messageKey = message ? message.index + ':' + message.text : 'ready'
        return <div className={'conference-seat seat-' + player} key={player}>
          <div className="desktop-thought">
            <Thought key={messageKey} message={message} speaker={player}/>
          </div>
          <div className="seat-display">
            <img className={'pawn' + (message ? ' pawn-spoke' : '')} key={messageKey}
              src={pawn[player]} width="178" height="304" alt="" draggable="false"/>
            <span className={'seat-name tone-' + player}>
              Player {player}{you === player && <b>You</b>}
            </span>
            {player === 'B' && <img className="conference-table" src="/conference/table.png"
              width="690" height="338" alt="" draggable="false"/>}
          </div>
        </div>
      })}
    </div>
  </section>
}
