<template>
  <section class="recognition-console" aria-labelledby="camera-console-title">
    <header class="console-header">
      <div>
        <h2 id="camera-console-title">实时画面</h2>
        <p>检测框、分类结果与投放动画会同步更新。</p>
      </div>
      <div class="runtime-status" :class="runtimeStatusClass" aria-live="polite">
        <i :class="runtimeStatusIcon" aria-hidden="true"></i>
        <span>{{ runtimeStatusLabel }}</span>
      </div>
    </header>

    <div class="console-grid">
      <div class="camera-column">
        <div class="camera-viewport" :style="{ aspectRatio: cameraAspectRatio }">
          <video
            ref="videoRef"
            class="camera-video"
            autoplay
            playsinline
            muted
            aria-label="实时摄像头画面"
          ></video>
          <canvas ref="canvasRef" class="camera-canvas" aria-hidden="true"></canvas>

          <div v-if="!isStreaming && !isInitializing" class="camera-placeholder">
            <i class="bi bi-camera-video" aria-hidden="true"></i>
            <strong>摄像头尚未开启</strong>
            <span>浏览器会在开启时请求摄像头权限</span>
          </div>

          <div v-if="isInitializing" class="camera-overlay" role="status">
            <span class="spinner-border" aria-hidden="true"></span>
            <strong>正在连接摄像头</strong>
          </div>

          <div v-if="isStreaming" class="camera-metadata" aria-hidden="true">
            <span>{{ captureResolution }}</span>
            <span v-if="lastLatency !== null">{{ lastLatency }} ms</span>
          </div>
        </div>

        <div v-if="error" class="camera-message camera-message-error" role="alert">
          <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
          <div>
            <strong>摄像头不可用</strong>
            <p>{{ error }}</p>
          </div>
        </div>

        <div v-else-if="modelError" class="camera-message camera-message-warning" role="alert">
          <i class="bi bi-cpu" aria-hidden="true"></i>
          <div>
            <strong>模型状态获取失败</strong>
            <p>{{ modelError }}</p>
          </div>
        </div>

        <div class="camera-action-row">
          <div class="camera-controls">
            <CommonButton
              v-if="!isStreaming"
              theme="primary"
              size="md"
              :disabled="isInitializing"
              type="button"
              @click="startCamera"
            >
              <i class="bi bi-camera-video-fill me-2" aria-hidden="true"></i>
              {{ isInitializing ? '连接中' : '开启摄像头' }}
            </CommonButton>

            <template v-else>
              <CommonButton
                :theme="isDetecting ? 'danger' : 'success'"
                size="md"
                type="button"
                @click="toggleDetection"
              >
                <i
                  :class="isDetecting ? 'bi bi-stop-circle-fill' : 'bi bi-play-circle-fill'"
                  class="me-2"
                  aria-hidden="true"
                ></i>
                {{ isDetecting ? '停止识别' : '开始识别' }}
              </CommonButton>
              <CommonButton theme="cancel" size="md" type="button" @click="stopCamera">
                <i class="bi bi-camera-video-off-fill me-2" aria-hidden="true"></i>
                关闭摄像头
              </CommonButton>
            </template>
          </div>

          <p class="camera-privacy-note">
            仅稳定识别事件会保存快照。
          </p>
        </div>

        <BinAnimation
          ref="binAnimationRef"
          :categories="currentResults"
          :active="isDetecting"
        />
      </div>

      <aside class="result-column" aria-label="实时识别结果">
        <div class="latest-result" :class="{ 'has-result': topResult }">
          <div class="result-heading">
            <span>当前结果</span>
            <small v-if="isProcessing">分析中</small>
          </div>

          <template v-if="topResult">
            <strong class="result-category">{{ topResult.class_name }}</strong>
            <div class="confidence-line">
              <span>置信度</span>
              <b>{{ formatConfidence(topResult.confidence) }}</b>
            </div>
            <p>画面内共检测到 {{ currentResults.length }} 个目标</p>
          </template>
          <div v-else class="result-empty">
            <i class="bi bi-bounding-box" aria-hidden="true"></i>
            <span>{{ isDetecting ? '正在等待稳定目标' : '开始识别后在此显示结果' }}</span>
          </div>
        </div>

        <dl class="session-metrics">
          <div>
            <dt>本次已记录</dt>
            <dd>{{ sessionRecords.length }}</dd>
          </div>
          <div>
            <dt>画面目标</dt>
            <dd>{{ currentResults.length }}</dd>
          </div>
          <div>
            <dt>推理设备</dt>
            <dd class="device-value">{{ modelStatus?.device || '检测中' }}</dd>
          </div>
        </dl>

        <div class="record-panel">
          <div class="record-panel-heading">
            <h3>本次记录</h3>
            <router-link to="/user/history">查看全部</router-link>
          </div>

          <ol v-if="sessionRecords.length" class="record-list">
            <li v-for="record in sessionRecords" :key="record.id">
              <span class="record-icon" :class="getCategoryClass(record.result.class_name)">
                <i class="bi bi-check2" aria-hidden="true"></i>
              </span>
              <div>
                <strong>{{ record.result.class_name }}</strong>
                <span>{{ record.time }}</span>
              </div>
              <b>{{ formatConfidence(record.result.confidence) }}</b>
            </li>
          </ol>

          <div v-else class="record-empty">
            <i class="bi bi-clock-history" aria-hidden="true"></i>
            <p>稳定识别后，记录会自动出现在这里。</p>
          </div>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import BinAnimation from '@/components/BinAnimation.vue'
import CommonButton from '@/components/CommonButton.vue'
import { useApi } from '@/composables/useApi'

const props = defineProps({
  detectionInterval: {
    type: Number,
    default: 700,
  },
})

const emit = defineEmits(['error', 'recorded'])
const { detectRealtime, getModelStatus } = useApi()

const videoRef = ref(null)
const canvasRef = ref(null)
const binAnimationRef = ref(null)
const mediaStream = ref(null)
const isStreaming = ref(false)
const isInitializing = ref(false)
const isDetecting = ref(false)
const isProcessing = ref(false)
const error = ref('')
const modelError = ref('')
const modelStatus = ref(null)
const currentResults = ref([])
const sessionRecords = ref([])
const lastLatency = ref(null)
const cameraAspectRatio = ref('16 / 9')
const captureResolution = ref('640 x 360')

let detectionTimer = null
let offscreenCanvas = null
let consecutiveErrors = 0

const topResult = computed(() => currentResults.value[0] || null)

const runtimeStatusLabel = computed(() => {
  if (error.value) return '连接异常'
  if (isDetecting.value) return '正在识别'
  if (isStreaming.value) return '摄像头就绪'
  return '等待开启'
})

const runtimeStatusClass = computed(() => ({
  'is-error': Boolean(error.value),
  'is-active': isDetecting.value,
  'is-ready': isStreaming.value && !isDetecting.value,
}))

const runtimeStatusIcon = computed(() => {
  if (error.value) return 'bi bi-exclamation-circle'
  if (isDetecting.value) return 'bi bi-record-circle'
  if (isStreaming.value) return 'bi bi-camera-video-fill'
  return 'bi bi-camera-video'
})

const formatConfidence = (confidence) => `${((confidence || 0) * 100).toFixed(1)}%`

const getCategoryClass = (className) => {
  const classes = {
    有害垃圾: 'harmful',
    可回收垃圾: 'recyclable',
    厨余垃圾: 'kitchen',
    其他垃圾: 'other',
  }
  return classes[className] || 'other'
}

const loadModelStatus = async () => {
  try {
    modelStatus.value = await getModelStatus()
    modelError.value = ''
  } catch (statusError) {
    modelError.value = statusError.message || '无法连接识别服务'
  }
}

const describeCameraError = (cameraError) => {
  if (!window.isSecureContext && window.location.hostname !== 'localhost') {
    return '非本机访问需要 HTTPS，浏览器才允许调用摄像头。'
  }
  if (cameraError?.name === 'NotAllowedError') return '摄像头权限被拒绝，请在浏览器地址栏中允许访问。'
  if (cameraError?.name === 'NotFoundError') return '没有发现可用摄像头，请检查设备连接。'
  if (cameraError?.name === 'NotReadableError') return '摄像头正被其他程序占用，请关闭占用程序后重试。'
  return '无法启动摄像头，请检查浏览器权限和设备连接。'
}

const startCamera = async () => {
  error.value = ''
  if (!navigator.mediaDevices?.getUserMedia) {
    error.value = '当前浏览器不支持摄像头访问，请使用新版 Chrome、Edge 或 Safari。'
    return
  }

  isInitializing.value = true
  try {
    mediaStream.value = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: { ideal: 'environment' },
      },
      audio: false,
    })
    const video = videoRef.value
    video.srcObject = mediaStream.value
    await new Promise((resolve) => {
      video.onloadedmetadata = resolve
    })
    await video.play()
    const width = video.videoWidth || 1280
    const height = video.videoHeight || 720
    cameraAspectRatio.value = `${width} / ${height}`
    isStreaming.value = true
    resizeCanvas(width, height)
  } catch (cameraError) {
    error.value = describeCameraError(cameraError)
    emit('error', cameraError)
  } finally {
    isInitializing.value = false
  }
}

const resizeCanvas = (sourceWidth, sourceHeight) => {
  const maxWidth = 640
  const scale = Math.min(1, maxWidth / sourceWidth)
  const inferenceWidth = Math.max(1, Math.round(sourceWidth * scale))
  const inferenceHeight = Math.max(1, Math.round(sourceHeight * scale))
  if (!offscreenCanvas) offscreenCanvas = document.createElement('canvas')
  offscreenCanvas.width = inferenceWidth
  offscreenCanvas.height = inferenceHeight

  // 推理帧保持 640px 上限以控制请求体积，叠加层使用摄像头原始分辨率。
  // 这样 3px 边线和 22px 标签不会因 CSS 放大而变粗，视觉与原 Qt 界面一致。
  canvasRef.value.width = sourceWidth
  canvasRef.value.height = sourceHeight
  captureResolution.value = `${inferenceWidth} x ${inferenceHeight}`
}

const stopCamera = () => {
  stopDetection()
  mediaStream.value?.getTracks().forEach((track) => track.stop())
  mediaStream.value = null
  if (videoRef.value) videoRef.value.srcObject = null
  isStreaming.value = false
  currentResults.value = []
  clearCanvas()
}

const toggleDetection = () => {
  if (isDetecting.value) stopDetection()
  else startDetection()
}

const startDetection = () => {
  if (!isStreaming.value || isDetecting.value) return
  error.value = ''
  consecutiveErrors = 0
  isDetecting.value = true
  detectFrame()
}

const stopDetection = () => {
  isDetecting.value = false
  if (detectionTimer) {
    window.clearTimeout(detectionTimer)
    detectionTimer = null
  }
  isProcessing.value = false
  currentResults.value = []
  clearCanvas()
}

const clearCanvas = () => {
  const canvas = canvasRef.value
  const context = canvas?.getContext('2d')
  if (context && canvas) context.clearRect(0, 0, canvas.width, canvas.height)
}

const canvasToBlob = (canvas) => new Promise((resolve) => {
  canvas.toBlob(resolve, 'image/jpeg', 0.82)
})

const scheduleNextFrame = () => {
  if (!isDetecting.value) return
  detectionTimer = window.setTimeout(detectFrame, props.detectionInterval)
}

const detectFrame = async () => {
  const video = videoRef.value
  if (!video || !canvasRef.value || !isDetecting.value || isProcessing.value) return

  isProcessing.value = true
  try {
    if (!offscreenCanvas || !offscreenCanvas.width) {
      resizeCanvas(video.videoWidth || 1280, video.videoHeight || 720)
    }
    const context = offscreenCanvas.getContext('2d', { alpha: false })
    context.drawImage(video, 0, 0, offscreenCanvas.width, offscreenCanvas.height)
    const blob = await canvasToBlob(offscreenCanvas)
    if (!blob) throw new Error('摄像头截帧失败')

    const startedAt = performance.now()
    const result = await detectRealtime(new File([blob], 'camera-frame.jpg', { type: 'image/jpeg' }))
    lastLatency.value = Math.round(performance.now() - startedAt)
    consecutiveErrors = 0

    if (!isDetecting.value) return
    currentResults.value = Array.isArray(result.results) ? result.results : []
    drawResults(currentResults.value)

    if (result.recorded && currentResults.value.length) {
      const record = {
        id: result.history_id,
        time: new Date(result.recorded_at || Date.now()).toLocaleTimeString('zh-CN', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }),
        result: currentResults.value[0],
      }
      sessionRecords.value.unshift(record)
      if (sessionRecords.value.length > 8) sessionRecords.value.pop()
      binAnimationRef.value?.dropItem(record.result.class_name)
      emit('recorded', record)
    }
  } catch (detectionError) {
    consecutiveErrors += 1
    if (consecutiveErrors >= 3) {
      error.value = detectionError.message || '识别服务连续请求失败，请检查后端服务。'
      stopDetection()
      emit('error', detectionError)
    }
  } finally {
    isProcessing.value = false
    scheduleNextFrame()
  }
}

const drawResults = (results) => {
  const canvas = canvasRef.value
  if (!canvas) return
  const context = canvas.getContext('2d')
  context.clearRect(0, 0, canvas.width, canvas.height)
  context.font = '22px "Microsoft YaHei", sans-serif'
  context.textBaseline = 'top'

  // 与原 Qt/Pillow 画框颜色保持一致：有害红、可回收绿、厨余橙、其他灰。
  const colors = {
    有害垃圾: 'rgb(255, 0, 0)',
    可回收垃圾: 'rgb(0, 200, 0)',
    厨余垃圾: 'rgb(255, 140, 0)',
    其他垃圾: 'rgb(128, 128, 128)',
  }

  const inferenceWidth = offscreenCanvas?.width || canvas.width
  const inferenceHeight = offscreenCanvas?.height || canvas.height
  const scaleX = canvas.width / inferenceWidth
  const scaleY = canvas.height / inferenceHeight

  results.forEach((item) => {
    if (!Array.isArray(item.bbox) || item.bbox.length !== 4) return
    const [rawX1, rawY1, rawX2, rawY2] = item.bbox
    const x1 = rawX1 * scaleX
    const y1 = rawY1 * scaleY
    const x2 = rawX2 * scaleX
    const y2 = rawY2 * scaleY
    const color = colors[item.class_name] || colors.其他垃圾
    const label = `${item.class_name} ${Math.round((item.confidence || 0) * 100)}%`
    const labelWidth = context.measureText(label).width + 8
    const labelHeight = 28
    const labelY = Math.max(0, y1 - labelHeight)

    context.strokeStyle = color
    context.lineWidth = 3
    context.strokeRect(x1, y1, x2 - x1, y2 - y1)
    context.fillStyle = color
    context.fillRect(x1, labelY, labelWidth, labelHeight)
    context.fillStyle = 'rgb(255, 255, 255)'
    context.fillText(label, x1 + 4, labelY + 2)
  })
}

const handleVisibilityChange = () => {
  if (document.hidden && isDetecting.value) stopDetection()
}

onMounted(() => {
  loadModelStatus()
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onUnmounted(() => {
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  stopCamera()
})
</script>
