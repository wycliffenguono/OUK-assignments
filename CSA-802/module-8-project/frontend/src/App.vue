<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const events = ref([])
const status = ref('connecting')
const message = ref('')
const pushStatus = ref('not enabled')
const ws = ref(null)

const form = ref({ title: '', description: '', location: '', event_date: '', capacity: 100 })
const regForms = ref({})

function regForm(id) {
  if (!regForms.value[id]) regForms.value[id] = { name: '', email: '' }
  return regForms.value[id]
}

let reconnectTimer = null

function connect() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  const socket = new WebSocket(proto + '://' + location.host + '/ws')
  ws.value = socket
  socket.onopen = () => {
    status.value = 'connected'
  }
  socket.onclose = () => {
    status.value = 'disconnected'
    reconnectTimer = setTimeout(connect, 2000)
  }
  socket.onmessage = (e) => {
    const msg = JSON.parse(e.data)
    if (msg.type === 'snapshot') {
      events.value = msg.events
    } else if (msg.type === 'event_created') {
      events.value = [...events.value, msg.event].sort((a, b) => a.event_date.localeCompare(b.event_date))
    } else if (msg.type === 'registration') {
      const ev = events.value.find((x) => x.id === msg.event_id)
      if (ev) ev.registered = msg.registered
    }
    if (msg.type === 'event_created' || msg.type === 'registration') {
      if (Notification.permission === 'granted') {
        new Notification('School Events', { body: msg.type === 'event_created' ? 'New event: ' + msg.event.title : 'New registration for event ' + msg.event_id })
      }
    }
  }
}

async function createEvent() {
  message.value = ''
  const res = await fetch('/api/events', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
  })
  const body = await res.json()
  if (!res.ok) {
    message.value = body.detail || 'Could not create event.'
    return
  }
  form.value = { title: '', description: '', location: '', event_date: '', capacity: 100 }
}

async function register(id) {
  const data = regForm(id)
  const res = await fetch('/api/events/' + id + '/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  const body = await res.json()
  if (!res.ok) {
    message.value = body.detail || 'Registration failed.'
    return
  }
  data.name = ''
  data.email = ''
  message.value = 'Registered.'
}

function urlBase64ToUint8Array(base64String) {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const raw = atob(base64)
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)))
}

async function enablePush() {
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
    pushStatus.value = 'Push not supported in this browser.'
    return
  }
  const permission = await Notification.requestPermission()
  if (permission !== 'granted') {
    pushStatus.value = 'Permission denied.'
    return
  }
  const keyRes = await fetch('/api/push/public-key')
  const { publicKey } = await keyRes.json()
  const reg = await navigator.serviceWorker.ready
  const sub = await reg.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(publicKey),
  })
  const res = await fetch('/api/push/subscribe', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(sub),
  })
  pushStatus.value = res.ok ? 'Push enabled.' : 'Could not save subscription.'
}

onMounted(connect)
onBeforeUnmount(() => {
  if (reconnectTimer) clearTimeout(reconnectTimer)
  if (ws.value) ws.value.close()
})
</script>

<template>
  <main>
    <h1>School Event Management</h1>
    <p class="status">Live connection: {{ status }}</p>
    <p>
      <button @click="enablePush">Enable notifications</button>
      <span class="status"> {{ pushStatus }}</span>
    </p>

    <section>
      <h2>Create event</h2>
      <div class="form-row"><label>Title</label><input v-model="form.title" /></div>
      <div class="form-row"><label>Description</label><input v-model="form.description" /></div>
      <div class="form-row"><label>Location</label><input v-model="form.location" /></div>
      <div class="form-row"><label>Date and time</label><input v-model="form.event_date" type="datetime-local" /></div>
      <div class="form-row"><label>Capacity</label><input v-model.number="form.capacity" type="number" min="1" /></div>
      <button @click="createEvent">Create event</button>
      <p class="msg">{{ message }}</p>
    </section>

    <section>
      <h2>Events</h2>
      <p v-if="events.length === 0" class="status">No events yet.</p>
      <div v-for="ev in events" :key="ev.id" class="event">
        <h3>{{ ev.title }}</h3>
        <p>{{ ev.description }}</p>
        <p>Location: {{ ev.location }}</p>
        <p>Date: {{ ev.event_date.replace('T', ' ') }}</p>
        <p>Registered: {{ ev.registered }} / {{ ev.capacity }}</p>
        <div class="form-row">
          <input v-model="regForm(ev.id).name" placeholder="Name" />
          <input v-model="regForm(ev.id).email" placeholder="Email" />
          <button @click="register(ev.id)">Register</button>
        </div>
      </div>
    </section>
  </main>
</template>
