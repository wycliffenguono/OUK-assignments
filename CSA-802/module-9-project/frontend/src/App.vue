<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const token = ref('')
const summary = ref(null)
const orders = ref([])
const logs = ref([])
const message = ref('')
const busy = ref(false)
let timer = null

const loginForm = ref({ client_id: 'shop-client', client_secret: 'shop-secret' })
const orderForm = ref({ customer_email: '', item: '', quantity: 1, amount: 10 })

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) }
  if (token.value) headers.Authorization = 'Bearer ' + token.value
  if (options.body) headers['Content-Type'] = 'application/json'
  const res = await fetch(path, { ...options, headers })
  const body = await res.json()
  if (!res.ok) throw new Error(body.detail || 'Request failed')
  return body
}

async function connect() {
  try {
    const res = await fetch('/oauth/token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...loginForm.value, grant_type: 'client_credentials' }),
    })
    const body = await res.json()
    if (!res.ok) throw new Error(body.detail || 'Login failed')
    token.value = body.access_token
    message.value = 'Connected.'
    await refresh()
    timer = setInterval(refresh, 5000)
  } catch (e) {
    message.value = e.message
  }
}

async function refresh() {
  if (!token.value) return
  try {
    const [s, o, l] = await Promise.all([
      api('/api/monitor/summary'),
      api('/api/orders'),
      api('/api/logs'),
    ])
    summary.value = s
    orders.value = o
    logs.value = l
  } catch (e) {
    message.value = e.message
  }
}

async function createOrder() {
  busy.value = true
  message.value = ''
  try {
    const res = await api('/api/orders', { method: 'POST', body: JSON.stringify(orderForm.value) })
    message.value = 'Order ' + res.order.order_ref + ' created.'
    orderForm.value = { customer_email: '', item: '', quantity: 1, amount: 10 }
    await refresh()
  } catch (e) {
    message.value = e.message
  }
  busy.value = false
}

async function retry(ref) {
  try {
    await api('/api/orders/' + ref + '/retry', { method: 'POST' })
    message.value = 'Retried ' + ref
    await refresh()
  } catch (e) {
    message.value = e.message
  }
}

onMounted(() => { if (timer) clearInterval(timer) })
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <main>
    <h1>Cloud Order Integration</h1>

    <section v-if="!token">
      <h2>Sign in</h2>
      <div class="row"><label>Client ID</label><input v-model="loginForm.client_id" /></div>
      <div class="row"><label>Client secret</label><input v-model="loginForm.client_secret" type="password" /></div>
      <button @click="connect">Connect</button>
      <p class="msg">{{ message }}</p>
    </section>

    <template v-else>
      <p class="msg">{{ message }}</p>

      <section v-if="summary">
        <h2>Integration status</h2>
        <p class="stats">
          <span>Orders: {{ summary.total_orders }}</span>
          <span>Fully synced: {{ summary.fully_synced }}</span>
          <span>Pending sync: {{ summary.pending_sync }}</span>
          <span>Sync attempts: {{ summary.sync_attempts }}</span>
        </p>
        <p class="stats">
          <span v-for="(state, name) in summary.services" :key="name">{{ name }}: {{ state }}</span>
        </p>
      </section>

      <section>
        <h2>New order</h2>
        <div class="row"><label>Customer email</label><input v-model="orderForm.customer_email" /></div>
        <div class="row"><label>Item</label><input v-model="orderForm.item" /></div>
        <div class="row"><label>Quantity</label><input v-model.number="orderForm.quantity" type="number" min="1" /></div>
        <div class="row"><label>Amount</label><input v-model.number="orderForm.amount" type="number" min="1" /></div>
        <button :disabled="busy" @click="createOrder">Create and sync</button>
      </section>

      <section>
        <h2>Orders</h2>
        <table>
          <thead>
            <tr><th>Ref</th><th>Email</th><th>Item</th><th>Qty</th><th>Amount</th><th>Status</th><th>Sheet</th><th>Email sent</th><th></th></tr>
          </thead>
          <tbody>
            <tr v-for="o in orders" :key="o.order_ref">
              <td>{{ o.order_ref }}</td>
              <td>{{ o.customer_email }}</td>
              <td>{{ o.item }}</td>
              <td>{{ o.quantity }}</td>
              <td>{{ o.amount }}</td>
              <td>{{ o.status }}</td>
              <td>{{ o.sheet_synced ? 'yes' : 'no' }}</td>
              <td>{{ o.email_sent ? 'yes' : 'no' }}</td>
              <td><button @click="retry(o.order_ref)">Retry sync</button></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section>
        <h2>Sync log</h2>
        <table>
          <thead>
            <tr><th>Time</th><th>Order</th><th>Target</th><th>Action</th><th>Status</th><th>Attempt</th><th>Message</th></tr>
          </thead>
          <tbody>
            <tr v-for="l in logs" :key="l.id">
              <td>{{ l.created_at.replace('T', ' ').slice(0, 19) }}</td>
              <td>{{ l.order_ref }}</td>
              <td>{{ l.target }}</td>
              <td>{{ l.action }}</td>
              <td>{{ l.status }}</td>
              <td>{{ l.attempt }}</td>
              <td>{{ l.message }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </main>
</template>
