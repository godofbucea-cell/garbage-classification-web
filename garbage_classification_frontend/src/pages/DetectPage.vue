<template>
  <div v-if="!isLoggedIn" class="container mt-5">
    <div class="alert alert-warning">
      请先<a href="#" @click.prevent="openLogin">登录</a>以使用图片上传或摄像头识别功能。
    </div>
  </div>

  <main v-else class="detect-page-wrapper">
    <section class="detect-intro" aria-labelledby="detect-title">
      <div>
        <h1 id="detect-title">识别检测</h1>
        <p class="detect-summary">
          可以上传单张图片，也可以开启摄像头进行实时检测。
        </p>
      </div>
      <router-link class="history-link" to="/user/history">
        <i class="bi bi-clock-history" aria-hidden="true"></i>
        查看识别记录
      </router-link>
    </section>

    <div v-if="message" :class="`alert alert-${messageType} detect-alert`" role="status">
      {{ message }}
    </div>

    <div class="detect-mode-switch" aria-label="选择检测方式">
      <button
        type="button"
        class="detect-mode-button"
        :class="{ 'is-active': activeMode === 'camera' }"
        :aria-pressed="activeMode === 'camera'"
        @click="setMode('camera')"
      >
        <i class="bi bi-camera-video" aria-hidden="true"></i>
        实时摄像头
      </button>
      <button
        type="button"
        class="detect-mode-button"
        :class="{ 'is-active': activeMode === 'upload' }"
        :aria-pressed="activeMode === 'upload'"
        @click="setMode('upload')"
      >
        <i class="bi bi-image" aria-hidden="true"></i>
        上传图片
      </button>
    </div>

    <CameraDetect
      v-if="activeMode === 'camera'"
      @error="handleCameraError"
      @recorded="handleRecorded"
    />
    <ImageUploadDetect
      v-else
      @error="handleUploadError"
      @completed="handleUploadCompleted"
    />

    <section class="camera-guidance" aria-labelledby="guidance-title">
      <i class="bi bi-lightbulb" aria-hidden="true"></i>
      <div>
        <h2 id="guidance-title">识别提示</h2>
        <p v-if="activeMode === 'camera'">保持光线均匀，让物品完整入镜并短暂停留，可获得更稳定的结果。</p>
        <p v-else>尽量选择主体清晰、光线均匀的图片，避免物品过小或被大面积遮挡。</p>
      </div>
    </section>
  </main>
</template>

<script setup>
import { onUnmounted, ref } from 'vue'
import { useAuth } from '../composables/useAuth'
import { useAuthModal } from '../composables/useAuthModal'
import CameraDetect from '@/components/CameraDetect.vue'
import ImageUploadDetect from '@/components/ImageUploadDetect.vue'
import '../styles/pages/detect.css'

const { isLoggedIn } = useAuth()
const { openLogin } = useAuthModal()
const activeMode = ref('camera')
const message = ref('')
const messageType = ref('success')
let messageTimer = null

const showMessage = (text, type) => {
  message.value = text
  messageType.value = type
  if (messageTimer) window.clearTimeout(messageTimer)
  messageTimer = window.setTimeout(() => {
    message.value = ''
  }, 4500)
}

const handleCameraError = (cameraError) => {
  showMessage(cameraError?.message || '摄像头或识别服务出现异常，请检查权限与后端状态。', 'danger')
}

const handleRecorded = (record) => {
  showMessage(`${record.result.class_name} 已写入识别记录`, 'success')
}

const handleUploadError = (uploadError) => {
  showMessage(uploadError?.message || '图片检测失败，请检查文件和后端状态。', 'danger')
}

const handleUploadCompleted = (result) => {
  const targetCount = Array.isArray(result?.results) ? result.results.length : 0
  if (!targetCount) {
    showMessage('检测完成，但没有发现垃圾物品。', 'warning')
    return
  }
  showMessage(`检测完成，共发现 ${targetCount} 个目标，结果已写入识别记录。`, 'success')
}

const setMode = (mode) => {
  activeMode.value = mode
  message.value = ''
}

onUnmounted(() => {
  if (messageTimer) window.clearTimeout(messageTimer)
})
</script>
