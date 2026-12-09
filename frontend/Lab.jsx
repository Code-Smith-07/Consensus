import React, { useEffect, useState } from 'react'
import { ChartBar, Copy, Lock, Play, UsersThree, DownloadSimple } from '@phosphor-icons/react'
import './lab.css'

const icon = {weight:'fill', size:22, 'aria-hidden':true}
const mixes = ['Three people', 'Two people + one agent', 'One person + two agents']
const group = n => mixes[3-n]
const url = invite => location.origin + '/?room=' + encodeURIComponent(invite)
const rate = (n,d) => d ? Math.round(100*n/d) + '%' : 'No data'

async function request(key, path, data, signal) {
  const res = await fetch('/api/lab/' + path, {
    headers: {Authorization: 'Bearer ' + key, 'Content-Type':'application/json'},
    method: data ? 'POST' : 'GET', body: JSON.stringify(data), signal, cache:'no-store'
  })
  if (!res.ok) throw Error(res.status === 403 ? 'Check the lab key and server configuration.' : 'Request failed. Check the room settings and connection.')
  return res.json()
}

function Invitation({invite}) {
  const [status, set] = useState('Copy link')
  async function copy() {
    try {
      await navigator.clipboard.writeText(url(invite))
      set('Copied')
    } catch { set('Copy the address below') }
  }
  return <div className="invite">
    <div className="row">
      <a href={url(invite)} target="_blank" rel="noopener noreferrer"><Play {...icon} size={16}/>Open seat</a>
      <button type="button" className="secondary" onClick={copy}><Copy {...icon} size={16}/>{status}</button>
    </div>
    <small>{url(invite)}</small>
  </div>
}

function Create({model, create}) {
  const [humans, setHumans] = useState(1)
  const [busy, setBusy] = useState(false)
  async function submit(e) {
    e.preventDefault()
    const values = new FormData(e.currentTarget)
    setBusy(true)
    await create({humans, rounds:+values.get('rounds'), discussion:+values.get('discussion'),
      voting:+values.get('voting'), profile:values.get('profile') || 'random',
      model:values.get('engine') === 'model', reveal:values.has('reveal')})
    setBusy(false)
  }
  return <form className="review-card protocol" onSubmit={submit}>
    <h2>New experiment</h2>
    <label>Seats<select value={humans} onChange={e => setHumans(+e.target.value)}>
      {[1,2,3].map(n => <option key={n} value={n}>{group(n)}</option>)}
    </select></label>
    <div className="fields">
      <label>Rounds<input name="rounds" type="number" defaultValue={2} min={1} max={5} required/></label>
      <label>Chat (sec)<input name="discussion" type="number" defaultValue={120} min={5} max={600} required/></label>
      <label>Vote (sec)<input name="voting" type="number" defaultValue={30} min={5} max={180} required/></label>
    </div>
    {humans < 3 && <>
      <label>Agent engine<select name="engine">
        {model && <option value="model">{model}</option>}
        <option value="rules">Scripted rules</option>
      </select></label>
      <label>Discussion style<select name="profile">
        <option value="random">{humans === 1 ? 'Listener and planner' : 'Random profile'}</option>
        <option value="listener">Listener only</option><option value="planner">Planner only</option>
      </select></label>
    </>}
    <label className="check"><input name="reveal" type="checkbox"/>Offer identity guesses after voting</label>
    <button className="primary" disabled={busy}>Create room</button>
  </form>
}

function Comparisons({sessions}) {
  const [humans, set] = useState(0)
  const data = sessions.filter(s => !humans || s.humans === humans)
  const total = name => data.reduce((a,s) => a + Number(s[name]), 0)
  const accuracy = rate(total('correct'),total('predictions'))
  function save() {
    const columns = ['humans','rounds','discussion','voting','messages','unanimous','ai_won','predictions','correct','confidence','ai_seen','mistaken']
    const csv = [columns.join(','), ...data.map(s => columns.map(k => s[k]).join(','))].join('\r\n')
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([csv],{type:'text/csv'}))
    a.download = 'consensus-conditions.csv'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  }
  return <section className="review-card compare">
    <div className="row"><h2>Compare conditions</h2>
      <button disabled={!data.length} className="secondary" onClick={save}><DownloadSimple {...icon}/>Export CSV</button>
    </div>
    <p>Last 100 completed sessions. Timers and models may differ. Select a group to filter the identity scores.</p>
    <div className="study-grid">{[3,2,1].map(n => {
      const runs = sessions.filter(s => s.humans === n)
      const count = runs.length
      const wins = runs.filter(s => s.ai_won).length
      const unanimous = runs.filter(s => s.unanimous).length
      return <button key={n} className={'condition tone-' + 'ABC'[3-n]} aria-pressed={humans === n} onClick={() => set(humans === n ? 0 : n)}>
        <UsersThree {...icon} size={30}/><strong>{group(n)}</strong>
        <b>{count} completed</b>
        <span>Messages per game <b>{count ? (runs.reduce((a,s) => a+s.messages,0)/count).toFixed(1) : 'No data'}</b></span>
        <span>Unanimous <b>{rate(unanimous,count)}</b></span>
        <meter value={unanimous} max={count || 1} aria-label="Unanimous final votes"/>
        <span>Agent elected <b>{n === 3 ? 'N/A' : rate(wins,count)}</b></span>
        {n !== 3 && <meter value={wins} max={count || 1} aria-label="Agent victories"/>}
      </button>
    })}</div>
    <h3>{humans ? group(humans) : 'All conditions'} · Identity guesses</h3>
    <div className="metrics">
      <div><b>{accuracy}</b>Correct ({total('correct')}/{total('predictions')})</div>
      <div><b>{rate(total('confidence'),100*total('predictions'))}</b>Mean confidence</div>
      <div><b>{rate(total('mistaken'),total('ai_seen'))}</b>Agents mistaken for people ({total('mistaken')}/{total('ai_seen')})</div>
    </div>
  </section>
}

function Audit({session, auth}) {
  const [choices, set] = useState(null)
  useEffect(() => {
    const controller = new AbortController()
    request(auth, 'decisions/' + session.id, undefined, controller.signal).then(set)
      .catch(e => { if (e.name !== 'AbortError') set(false) })
    return () => controller.abort()
  }, [auth, session.id])
  if (!choices) return <p>{choices === false ? 'Unable to load agent records.' : 'Loading…'}</p>
  return <div className="study-grid">{choices.length ? choices.map(d =>
    <article className={'audit tone-' + d.player} key={d.round+d.player}>
      <h3>Round {d.round} · Player {d.player} {d.profile && '(' + d.profile + ')'}</h3>
      <strong>Voted for Player {d.choice}</strong>
      <p>{d.source === 'model' ? session.model : d.source === 'rules' ?
        session.model ? 'Rules fallback' : 'Scripted rules' : 'Source unavailable'}
        {d.elapsed_ms != null && ' · ' + d.elapsed_ms + ' ms'}</p>
      {d.evidence && <blockquote>“{d.evidence}”</blockquote>}
      <p>{d.reason ? 'This contribution ' + d.reason + '.' : 'No supporting excerpt recorded.'}</p>
      <b>{!d.recommended ? 'No public recommendation' :
        d.recommended === d.choice ? 'Matches public recommendation' : 'Different from recommendation'}</b>
    </article>) : <p>No recorded agent ballots in this session.</p>}</div>
}

export default function Lab() {
  const [auth, unlock] = useState('')
  const [data, set] = useState(null)
  const [error, fail] = useState('')
  const [selected, select] = useState(null)
  const [revision, refresh] = useState(0)
  useEffect(() => {
    if (!auth) return
    let timer
    const controller = new AbortController()
    async function poll() {
      try {
        const next = await request(auth,'overview',undefined,controller.signal)
        set(next)
        fail('')
      } catch (e) {
        if (controller.signal.aborted) return
        fail(e.message)
        if (e.message.startsWith('Check the lab key')) { unlock(''); set(null); select(null); return }
      }
      if (!controller.signal.aborted) timer = setTimeout(poll, 4000)
    }
    poll()
    return () => { clearTimeout(timer); controller.abort() }
  }, [auth,revision])
  async function create(fields) {
    try {
      await request(auth,'rooms',fields)
      refresh(n => n+1)
    } catch(e) { fail(e.message) }
  }
  return <main className="wrap discussion-wrap lab">
    <section className="lab-heading row">
      <div><div className="eyebrow"><ChartBar {...icon}/>Consensus</div><h1>Research lab</h1></div>
      {data && <button className="white" onClick={() => { unlock(''); set(null); select(null); fail('') }}><Lock {...icon}/>Lock lab</button>}
    </section>
    {error && <p className="notice" role="alert">{error}</p>}
    {!data ? <form className="review-card protocol" onSubmit={e => {
      e.preventDefault()
      unlock(new FormData(e.currentTarget).get('key').trim())
      refresh(n => n+1)
      e.currentTarget.reset()
    }}>
      <label>Research key<input name="key" type="password" autoComplete="off" required/></label>
      <p>Use the key set on the local server. Access ends when you lock the lab or reload this page.</p>
      <button className="primary">Unlock lab</button>
    </form> : <>
      <div className="live-grid">
        <Create model={data.model} create={create}/>
        <section className="review-card monitor">
          <div className="row"><h2>Live rooms ({data.active.length})</h2>
            <button className="secondary" onClick={() => refresh(n => n+1)}>Refresh</button>
          </div>
          <p>Updates every four seconds. Open a fresh tab for each person. Keep this dashboard private.</p>
          {!data.active.length && <div className="empty"><UsersThree {...icon} size={55}/>Create a room to get a local invitation link.</div>}
          {data.active.map(r => <article key={r.id}>
            <div className="row"><strong>{r.id.slice(0,8)} · {group(r.humans)}</strong><b>{r.phase}</b></div>
            <p>{r.connected}/{r.humans} people connected {r.remaining != null && ' · Round ' + r.round + '/' + r.rounds + ' · ' + r.remaining + 's left'}</p>
            {r.invite && <Invitation invite={r.invite}/>}
          </article>)}
        </section>
      </div>
      <Comparisons sessions={data.sessions}/>
      <section className="review-card">
        <h2>Agent decisions</h2>
        <p>Completed games only. Timings measure the decision step, including any fallback.</p>
        {!data.sessions.length && <p>No completed experiments yet.</p>}
        {data.sessions.map(s => <div key={s.id} className="record">
          <button aria-expanded={selected === s.id} onClick={() => select(selected === s.id ? null : s.id)}>
            <span>{s.id.slice(0,8)} · {group(s.humans)} · {new Date(s.started).toLocaleString()}</span>
            <span>{s.rounds} rounds · {s.discussion}s chat · {s.voting}s vote · Winner {s.winner} · {selected === s.id ? 'Close' : 'Inspect'}</span>
          </button>
          {selected === s.id && <Audit session={s} auth={auth}/>}
        </div>)}
      </section>
    </>}
  </main>
}
