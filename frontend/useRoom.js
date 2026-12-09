import { useEffect, useRef, useState } from 'react'

export const invite = new URLSearchParams(location.search).get('room')
const seat = 'consensus-seat' + (invite ? '-' + invite : '')
export function useRoom() {
  const [joined, setJoined] = useState(() => !!sessionStorage.getItem(seat))
  const [room, setRoom] = useState(null)
  const [notice, setNotice] = useState('')
  const socket = useRef(null)

  function leave(message = '') {
    sessionStorage.removeItem(seat)
    setJoined(false)
    setNotice(message)
    setRoom(null)
  }

  useEffect(() => {
    if (!joined) return
    let retry, disposed = false
    function connect() {
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(protocol + '//' + location.host + '/ws')
      socket.current = ws
      ws.onopen = () => ws.send(JSON.stringify({ invite, token: sessionStorage.getItem(seat) }))
      ws.onmessage = event => {
        if (disposed) return
        const {token, expired, closed, ...state} = JSON.parse(event.data)
        if (closed) return leave('This room has started or expired. Ask for a fresh invitation.')
        if (expired) return leave('Your previous seat expired. Join a new group to continue.')
        sessionStorage.setItem(seat, token)
        setNotice('')
        setRoom({...state, ends: performance.now() + state.remaining * 1000})
      }
      ws.onclose = event => {
        if (disposed) return
        if (event.code === 4001) return leave('This seat is open in another tab.')
        setNotice('Connection interrupted. Reconnecting…')
        retry = setTimeout(connect, 1500)
      }
    }
    setNotice('Connecting…')
    connect()
    return () => {
      disposed = true
      clearTimeout(retry)
      socket.current?.close()
    }
  }, [joined])

  function send(action) {
    if (socket.current?.readyState !== WebSocket.OPEN) return false
    socket.current.send(JSON.stringify({...action, round: room.round}))
    return true
  }
  return {room, notice, joined, join: () => setJoined(true), leave, send}
}
