<template>
  <section class="recognition-console" aria-labelledby="upload-console-title">
    <header class="console-header">
      <div>
        <h2 id="upload-console-title">上传图片</h2>
        <p>选择一张图片，模型会标出目标并归入四类垃圾。</p>
      </div>
      <div class="runtime-status" :class="runtimeStatusClass" aria-live="polite">
        <i :class="runtimeStatusIcon" aria-hidden="true"></i>
        <span>{{ runtimeStatusLabel }}</span>
      </div>
    </header>

    <div class="console-grid upload-console-grid">
      <div class="camera-column upload-column">
        <input
          ref="fileInputRef"
          class="visually-hidden"
          type="file"
          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
          @change="handleFileChange"
        />

        <div
          class="upload-media-shell"
          :class="{ 'is-dragging': isDragging }"
          :style="{ aspectRatio: previewAspectRatio }"
          @dragenter.prevent="isDragging = true"
          @dragover.prevent="isDragging = true"
          @dragleave.prevent="isDragging = false"
          @drop.prevent="handleDrop"
        >
          <button
            v-if="!selectedFile"
            class="upload-dropzone"
            type="button"
            @click="openFilePicker"
          >
            <i class="bi bi-image" aria-hidden="true"></i>
            <strong>选择或拖入图片</strong>
            <span>支持 JPG、JPEG、PNG，单张不超过 5MB</span>
          </button>

          <img
            v-else
            class="upload-preview"
            :src="displayImage"
            :alt="previewAlt"
            @load="handlePreviewLoad"
          />

          <div v-if="isProcessing" class="camera-overlay upload-processing" role="status">
            <span class="spinner-border" aria-hidden="true"></span>
            <strong>正在分析图片</strong>
            <span>请稍候，检测结果即将显示</span>
          </div>
        </div>

        <div v-if="error" class="camera-message camera-message-error" role="alert">
          <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
          <div>
            <strong>图片检测失败</strong>
            <p>{{ error }}</p>
          </div>
        </div>

        <div v-if="selectedFile" class="upload-file-row">
          <div class="upload-file-info">
            <span class="upload-file-icon"><i class="bi bi-file-earmark-image" aria-hidden="true"></i></span>
            <div>
              <strong :title="selectedFile.name">{{ selectedFile.name }}</strong>
              <span>{{ formatFileSize(selectedFile.size) }}<template v-if="imageDimensions">，{{ imageDimensions }}</template></span>
            </div>
          </div>

          <div class="upload-actions">
            <button class="upload-secondary-action" type="button" :disabled="isProcessing" @click="openFilePicker">
              <i class="bi bi-arrow-repeat" aria-hidden="true"></i>
              更换图片
            </button>
            <button class="upload-primary-action" type="button" :disabled="isProcessing" @click="runDetection">
              <span v-if="isProcessing" class="spinner-border spinner-border-sm" aria-hidden="true"></span>
              <i v-else class="bi bi-search" aria-hidden="true"></i>
              {{ isProcessing ? '检测中' : hasCompleted ? '重新检测' : '开始检测' }}
            </button>
          </div>
        </div>

        <p class="upload-storage-note">
          <i class="bi bi-info-circle" aria-hidden="true"></i>
          上传图片会保存到本项目中，检测到目标后会写入识别记录。
        </p>

        <BinAnimation
          ref="binAnimationRef"
          :categories="resultItems"
          :active="hasCompleted && resultItems.length > 0"
        />
      </div>

      <aside class="result-column" aria-label="图片识别结果">
        <div class="latest-result" :class="{ 'has-result': topResult }">
          <div class="result-heading">
            <span>检测结果</span>
            <small v-if="isProcessing">分析中</small>
            <small v-else-if="hasCompleted">已完成</small>
          </div>

          <template v-if="topResult">
            <strong class="result-category">{{ topResult.class_name }}</strong>
            <div class="confidence-line">
              <span>最高置信度</span>
              <b>{{ formatConfidence(topResult.confidence) }}</b>
            </div>
            <p>图片中共检测到 {{ resultItems.length }} 个目标</p>
          </template>

          <div v-else class="result-empty">
            <i :class="hasCompleted ? 'bi bi-search' : 'bi bi-bounding-box'" aria-hidden="true"></i>
            <span>{{ hasCompleted ? '未检测到垃圾物品，可以更换图片重试' : '上传并检测后在此显示结果' }}</span>
          </div>
        </div>

        <dl class="session-metrics upload-metrics">
          <div>
            <dt>检测目标</dt>
            <dd>{{ resultItems.length }}</dd>
          </div>
          <div>
            <dt>平均置信度</dt>
            <dd>{{ hasCompleted ? formatConfidence(averageConfidence) : '--' }}</dd>
          </div>
          <div>
            <dt>历史记录</dt>
            <dd class="upload-history-value">{{ resultData?.history_id ? '已写入' : '未写入' }}</dd>
          </div>
        </dl>

        <div class="record-panel upload-result-panel">
          <div class="record-panel-heading">
            <h3>全部目标</h3>
            <router-link to="/user/history">查看记录</router-link>
          </div>

          <ol v-if="resultItems.length" class="upload-result-list">
            <li v-for="(item, index) in resultItems" :key="`${item.class}-${index}-${item.confidence}`">
              <span class="upload-result-index" :class="getCategoryClass(item.class_name)">{{ index + 1 }}</span>
              <div>
                <strong>{{ item.class_name }}</strong>
                <span>目标 {{ index + 1 }}</span>
              </div>
              <b>{{ formatConfidence(item.confidence) }}</b>
            </li>
          </ol>

          <div v-else class="record-empty">
            <i class="bi bi-card-checklist" aria-hidden="true"></i>
            <p>{{ hasCompleted ? '当前图片没有可显示的检测目标。' : '完成检测后，全部目标会列在这里。' }}</p>
          </div>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup>
import { computed, onUnmounted, ref } from 'vue'
import BinAnimation from '@/components/BinAnimation.vue'
import { useApi } from '@/composables/useApi'

const emit = defineEmits(['error', 'completed'])
const { detect } = useApi()

const MAX_FILE_SIZE = 5 * 1024 * 1024
const ALLOWED_EXTENSIONS = new Set(['jpg', 'jpeg', 'png'])
const ALLOWED_TYPES = new Set(['image/jpeg', 'image/png'])

const fileInputRef = ref(null)
const binAnimationRef = ref(null)
const selectedFile = ref(null)
const previewUrl = ref('')
const previewAspectRatio = ref('16 / 9')
const imageDimensions = ref('')
const resultData = ref(null)
const isDragging = ref(false)
const isProcessing = ref(false)
const error = ref('')

const resultItems = computed(() => (
  Array.isArray(resultData.value?.results) ? resultData.value.results : []
))
const topResult = computed(() => resultItems.value[0] || null)
const hasCompleted = computed(() => Boolean(resultData.value))
const displayImage = computed(() => resultData.value?.result_url_base64 || previewUrl.value)
const previewAlt = computed(() => (
  hasCompleted.value
    ? '垃圾检测结果，图片中包含识别框和分类标签'
    : '待检测图片预览'
))
const averageConfidence = computed(() => {
  if (typeof resultData.value?.average_confidence === 'number') {
    return resultData.value.average_confidence
  }
  if (!resultItems.value.length) return 0
  return resultItems.value.reduce((sum, item) => sum + Number(item.confidence || 0), 0) / resultItems.value.length
})

const runtimeStatusLabel = computed(() => {
  if (error.value) return '检测异常'
  if (isProcessing.value) return '正在检测'
  if (hasCompleted.value) return resultItems.value.length ? '检测完成' : '未发现目标'
  if (selectedFile.value) return '图片已就绪'
  return '等待上传'
})

const runtimeStatusClass = computed(() => ({
  'is-error': Boolean(error.value),
  'is-active': isProcessing.value,
  'is-ready': Boolean(selectedFile.value) && !error.value,
}))

const runtimeStatusIcon = computed(() => {
  if (error.value) return 'bi bi-exclamation-circle'
  if (isProcessing.value) return 'bi bi-cpu'
  if (hasCompleted.value) return resultItems.value.length ? 'bi bi-check-circle' : 'bi bi-search'
  if (selectedFile.value) return 'bi bi-image'
  return 'bi bi-cloud-arrow-up'
})

const openFilePicker = () => {
  if (!isProcessing.value) fileInputRef.value?.click()
}

const validateFile = (file) => {
  if (!file) return '没有选择图片'
  const extension = file.name.split('.').pop()?.toLowerCase() || ''
  if (!ALLOWED_EXTENSIONS.has(extension) || (file.type && !ALLOWED_TYPES.has(file.type))) {
    return '只支持 JPG、JPEG 或 PNG 格式图片'
  }
  if (file.size <= 0) return '图片文件为空'
  if (file.size > MAX_FILE_SIZE) return '单张图片不能超过 5MB'
  return ''
}

const releasePreview = () => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = ''
}

const selectFile = (file) => {
  const validationError = validateFile(file)
  if (validationError) {
    error.value = validationError
    emit('error', new Error(validationError))
    return
  }

  releasePreview()
  selectedFile.value = file
  previewUrl.value = URL.createObjectURL(file)
  previewAspectRatio.value = '16 / 9'
  imageDimensions.value = ''
  resultData.value = null
  binAnimationRef.value?.closeAll()
  error.value = ''
}

const handleFileChange = (event) => {
  selectFile(event.target.files?.[0])
  event.target.value = ''
}

const handleDrop = (event) => {
  isDragging.value = false
  selectFile(event.dataTransfer?.files?.[0])
}

const handlePreviewLoad = (event) => {
  const width = event.target.naturalWidth
  const height = event.target.naturalHeight
  if (!width || !height) return
  previewAspectRatio.value = `${width} / ${height}`
  imageDimensions.value = `${width} x ${height}`
}

const runDetection = async () => {
  if (!selectedFile.value || isProcessing.value) return
  isProcessing.value = true
  error.value = ''
  resultData.value = null
  binAnimationRef.value?.closeAll()

  try {
    resultData.value = await detect(selectedFile.value)
    const detectedCategories = [...new Set(
      resultItems.value
        .map((item) => item.class_name)
        .filter(Boolean),
    )]
    detectedCategories.forEach((category) => binAnimationRef.value?.dropItem(category))
    emit('completed', resultData.value)
  } catch (detectionError) {
    binAnimationRef.value?.closeAll()
    error.value = detectionError?.message || '无法完成图片检测，请检查后端服务。'
    emit('error', new Error(error.value))
  } finally {
    isProcessing.value = false
  }
}

const formatFileSize = (bytes) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const formatConfidence = (confidence) => `${(Number(confidence || 0) * 100).toFixed(1)}%`

const getCategoryClass = (className) => {
  const classes = {
    有害垃圾: 'harmful',
    可回收垃圾: 'recyclable',
    厨余垃圾: 'kitchen',
    其他垃圾: 'other',
  }
  return classes[className] || 'other'
}

onUnmounted(releasePreview)
</script>

<style scoped>
.upload-console-grid {
  min-height: 560px;
}

.upload-column {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.upload-media-shell {
  position: relative;
  isolation: isolate;
  width: 100%;
  min-height: 360px;
  overflow: hidden;
  border: 1px solid rgba(219, 227, 222, 0.42);
  border-radius: 16px;
  background: #111814;
  box-shadow: inset 0 0 0 1px rgba(235, 244, 238, 0.08);
  transition: border-color 180ms ease, box-shadow 180ms ease;
}

.upload-media-shell.is-dragging {
  border-color: #71bb8a;
  box-shadow: inset 0 0 0 2px rgba(113, 187, 138, 0.5);
}

.upload-dropzone {
  position: absolute;
  inset: 0;
  display: flex;
  width: 100%;
  height: 100%;
  min-height: 360px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.7rem;
  padding: 2rem;
  border: 0;
  color: #dce8e0;
  background: transparent;
  text-align: center;
  cursor: pointer;
}

.upload-dropzone i {
  color: #8fc5a1;
  font-size: 2.8rem;
}

.upload-dropzone strong {
  font-size: 1.05rem;
}

.upload-dropzone span,
.upload-processing span:last-child {
  color: #9bad9f;
  font-size: 0.82rem;
}

.upload-dropzone:focus-visible,
.upload-secondary-action:focus-visible,
.upload-primary-action:focus-visible {
  outline: 3px solid rgba(75, 157, 103, 0.45);
  outline-offset: -4px;
}

.upload-preview {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.upload-processing {
  gap: 0.65rem;
}

.upload-file-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: 1rem;
}

.upload-file-info {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 0.75rem;
}

.upload-file-icon {
  display: inline-grid;
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 10px;
  color: #165c32;
  background: #e9f5ed;
}

.upload-file-info > div {
  min-width: 0;
}

.upload-file-info strong,
.upload-file-info span {
  display: block;
}

.upload-file-info strong {
  max-width: 26rem;
  overflow: hidden;
  color: #17211c;
  font-size: 0.86rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.upload-file-info span {
  margin-top: 0.2rem;
  color: #5f6f66;
  font-family: Consolas, "SFMono-Regular", monospace;
  font-size: 0.7rem;
}

.upload-actions {
  display: flex;
  flex: 0 0 auto;
  gap: 0.65rem;
}

.upload-secondary-action,
.upload-primary-action {
  display: inline-flex;
  min-height: 42px;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  padding: 0.65rem 0.9rem;
  border-radius: 10px;
  font-size: 0.84rem;
  font-weight: 700;
  transition: border-color 180ms ease, background-color 180ms ease, transform 180ms ease;
}

.upload-secondary-action {
  border: 1px solid #d3ddd7;
  color: #314239;
  background: #f7f9f8;
}

.upload-primary-action {
  border: 1px solid #247a45;
  color: #f5faf7;
  background: #247a45;
}

.upload-secondary-action:hover:not(:disabled),
.upload-primary-action:hover:not(:disabled) {
  transform: translateY(-1px);
}

.upload-secondary-action:hover:not(:disabled) {
  border-color: #247a45;
  color: #165c32;
}

.upload-primary-action:hover:not(:disabled) {
  border-color: #165c32;
  background: #165c32;
}

.upload-secondary-action:disabled,
.upload-primary-action:disabled {
  opacity: 0.62;
  cursor: wait;
}

.upload-storage-note {
  display: flex;
  align-items: flex-start;
  gap: 0.45rem;
  margin: 0.85rem 0 0;
  color: #5f6f66;
  font-size: 0.76rem;
  line-height: 1.55;
}

.upload-storage-note i {
  margin-top: 0.08rem;
  color: #247a45;
}

.upload-metrics .upload-history-value {
  font-family: inherit;
  font-size: 0.78rem;
}

.upload-result-panel {
  min-height: 0;
}

.upload-result-list {
  max-height: 335px;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}

.upload-result-list li {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 0.7rem;
  padding: 0.75rem 0;
  border-bottom: 1px solid #dbe3de;
}

.upload-result-index {
  display: inline-grid;
  width: 31px;
  height: 31px;
  place-items: center;
  border-radius: 8px;
  color: #f8f9fa;
  background: #66706b;
  font-family: Consolas, "SFMono-Regular", monospace;
  font-size: 0.72rem;
  font-weight: 700;
}

.upload-result-index.harmful { background: #b9343e; }
.upload-result-index.recyclable { background: #3576ca; }
.upload-result-index.kitchen { background: #247a45; }
.upload-result-index.other { background: #66706b; }

.upload-result-list li > div {
  min-width: 0;
}

.upload-result-list strong,
.upload-result-list span {
  display: block;
}

.upload-result-list strong {
  overflow: hidden;
  color: #17211c;
  font-size: 0.84rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.upload-result-list span {
  margin-top: 0.18rem;
  color: #5f6f66;
  font-size: 0.7rem;
}

.upload-result-list li > b {
  color: #17211c;
  font-family: Consolas, "SFMono-Regular", monospace;
  font-size: 0.78rem;
}

@media (max-width: 767px) {
  .upload-console-grid,
  .upload-media-shell,
  .upload-dropzone {
    min-height: 280px;
  }

  .upload-file-row,
  .upload-actions {
    align-items: stretch;
    flex-direction: column;
  }

  .upload-file-info strong {
    max-width: calc(100vw - 7rem);
  }

  .upload-secondary-action,
  .upload-primary-action {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .upload-media-shell,
  .upload-secondary-action,
  .upload-primary-action {
    transition: none;
  }

  .upload-secondary-action:hover:not(:disabled),
  .upload-primary-action:hover:not(:disabled) {
    transform: none;
  }
}
</style>
