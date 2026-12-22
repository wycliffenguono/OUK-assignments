<script setup>
import { onMounted, ref } from 'vue'

const metrics = ref(null)
const predictions = ref([])
const message = ref('')
const busy = ref(false)
const file = ref(null)
const days = ref(7)

async function loadMetrics() {
  const res = await fetch('/api/metrics')
  if (res.ok) metrics.value = await res.json()
}

async function loadPredictions() {
  const res = await fetch('/api/predict?days=' + days.value, { method: 'POST' })
  if (res.ok) predictions.value = await res.json()
}

function onFile(e) {
  file.value = e.target.files[0]
}

async function upload() {
  if (!file.value) {
    message.value = 'Choose a CSV file first.'
    return
  }
  busy.value = true
  message.value = 'Uploading and processing...'
  const data = new FormData()
  data.append('file', file.value)
  const res = await fetch('/api/upload', { method: 'POST', body: data })
  const body = await res.json()
  busy.value = false
  if (!res.ok) {
    message.value = body.detail || 'Upload failed.'
    return
  }
  predictions.value = body.predictions
  metrics.value = body.metrics
  message.value = 'Uploaded ' + body.rows_received + ' rows. Model retrained.'
}

onMounted(async () => {
  await loadMetrics()
  await loadPredictions()
})
</script>

<template>
  <main>
    <h1>E-commerce Sales Prediction</h1>

    <section>
      <h2>Upload new sales data</h2>
      <p>CSV columns: sale_id, date, product_id, customer_id, quantity, unit_price, region, timezone, channel</p>
      <input type="file" accept=".csv" @change="onFile" />
      <button :disabled="busy" @click="upload">Upload and predict</button>
      <p class="msg">{{ message }}</p>
    </section>

    <section v-if="metrics">
      <h2>Model results</h2>
      <p class="stats">
        <span>Best model: {{ metrics.best_model }}</span>
        <span>CV RMSE: {{ metrics.cv_rmse_mean }}</span>
        <span>Test rows: {{ metrics.test_rows }}</span>
      </p>
      <table>
        <thead>
          <tr><th>Model</th><th>MAE</th><th>RMSE</th></tr>
        </thead>
        <tbody>
          <tr v-for="(r, name) in metrics.results" :key="name">
            <td>{{ name }}</td>
            <td>{{ r.mae }}</td>
            <td>{{ r.rmse }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section>
      <h2>Forecast</h2>
      <label>Days: </label>
      <select v-model.number="days" @change="loadPredictions">
        <option :value="7">7</option>
        <option :value="14">14</option>
        <option :value="30">30</option>
      </select>
      <table>
        <thead>
          <tr><th>Date</th><th>Product ID</th><th>Predicted sales</th></tr>
        </thead>
        <tbody>
          <tr v-for="(p, i) in predictions" :key="i">
            <td>{{ p.date }}</td>
            <td>{{ p.product_id }}</td>
            <td>{{ p.predicted_sales }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>
