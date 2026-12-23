<template>
  <div class="admin-page-wrapper">
    <PageHero
      title="管理后台"
      subtitle="系统数据统计与权限管理"
      ctaText="进入控制台"
      ctaLink="#admin-console"
    />
    
    <div class="admin-content" id="admin-console">
      <h2 v-reveal id="admin-stats-title" class="section-title hero-fade-in anim-delay-1">后台数据</h2>
      
      <!-- Tab Navigation -->
      <div v-reveal class="admin-tabs hero-fade-in anim-delay-1">
        <div 
          class="admin-tab-item" 
          :class="{ active: activeTab === 'overview' }"
          @click="activeTab = 'overview'"
        >
          数据概览
        </div>
        <div 
          class="admin-tab-item" 
          :class="{ active: activeTab === 'users' }"
          @click="activeTab = 'users'"
        >
          用户管理
        </div>
        <div 
          class="admin-tab-item" 
          :class="{ active: activeTab === 'logs' }"
          @click="activeTab = 'logs'"
        >
          系统日志
        </div>
      </div>

      <div v-if="message" :class="`alert alert-${messageType} mb-4`" role="alert">
        {{ message }}
      </div>

      <transition name="zoom-fade">
        <div v-if="actionNotice" 
            :class="['alert', `alert-${noticeType}`, 'border-0', 'shadow-lg', 'text-center', 'py-2', 'mb-4']" 
            role="alert">
          <i :class="noticeType === 'success' ? 'bi bi-check-circle-fill' : 'bi bi-x-circle-fill'" class="me-2"></i>
          {{ actionNotice }}
        </div>
      </transition>

      <!-- Tab Content: Overview -->
      <div v-reveal v-if="activeTab === 'overview'" class="tab-pane hero-fade-in anim-delay-1">
        <div class="row mb-4">
          <!-- Main Stats row -->
          <div class="col-md-3">
            <div class="card text-center h-100">
              <div class="card-body d-flex flex-column justify-content-center">
                <h6 class="mb-2 stats-label">总检测数</h6>
                <div class="stats-value-slot">
                  <h2 class="fw-bold mb-0 stats-value">{{ stats.total_detections || 0 }}</h2>
                </div>
              </div>
            </div>
          </div>
          <div class="col-md-3">
            <div class="card text-center h-100">
              <div class="card-body d-flex flex-column justify-content-center">
                <h6 class="mb-2 stats-label">总注册用户</h6>
                <div class="stats-value-slot">
                  <h2 class="fw-bold mb-0 stats-value">{{ stats.total_users || 0 }}</h2>
                </div>
              </div>
            </div>
          </div>
          <div class="col-md-3">
            <div class="card text-center h-100">
              <div class="card-body d-flex flex-column justify-content-center">
                <h6 class="mb-2 stats-label stats-label-shift">平均置信度</h6>
                <div class="stats-value-slot">
                  <div v-if="stats.avg_confidence && stats.avg_confidence > 0" class="gc-progress-container" style="max-width: 140px; margin: 0 auto;">
                    <div
                      class="gc-progress-bar"
                      :class="getProgressLevelClass(stats.avg_confidence)"
                      :style="{ width: `${(stats.avg_confidence * 100).toFixed(1)}%` }"
                    ></div>
                    <span class="gc-progress-label">{{ (stats.avg_confidence * 100).toFixed(1) }}%</span>
                  </div>
                  <div v-else class="small">暂无数据</div>
                </div>
              </div>
            </div>
          </div>
          <div class="col-md-3">
            <div class="card text-center h-100">
              <div class="card-body d-flex flex-column justify-content-center">
                <h6 class="mb-2 stats-label">今日活跃</h6>
                <div class="stats-value-slot">
                  <h2 class="fw-bold mb-0 stats-value">{{ stats.daily_active || 0 }}</h2>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="row">
          <!-- System Status -->
          <div class="col-md-4 mb-4">
            <div class="card h-100">
              <div class="card-body">
                <h6 class="card-title fw-bold mb-4">系统运行状态</h6>
                <div class="d-flex flex-column gap-3" aria-live="polite">
                  <div v-if="isLoadingSystemStatus" class="status-indicator" role="status">
                    <i class="bi bi-arrow-clockwise animate-spin text-muted" aria-hidden="true"></i>
                    <span class="text-muted">正在检查后端服务...</span>
                  </div>
                  <template v-else-if="systemStatusItems.length">
                    <div
                      v-for="item in systemStatusItems"
                      :key="item.key"
                      class="status-indicator"
                    >
                      <div
                        class="status-dot"
                        :class="item.available ? 'online' : 'offline'"
                        aria-hidden="true"
                      ></div>
                      <span class="text-muted">
                        {{ item.name }}: {{ item.state }}<template v-if="item.detail"> ({{ item.detail }})</template>
                      </span>
                    </div>
                  </template>
                  <div v-else class="status-indicator">
                    <div class="status-dot offline" aria-hidden="true"></div>
                    <span class="text-muted">{{ systemStatusError || '运行状态暂时不可用' }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Quick Actions -->
          <div class="col-md-4 mb-4">
            <div class="card h-100">
              <div class="card-body">
                <h6 class="card-title fw-bold mb-4">管理快捷入口</h6>
                <div class="row g-3">
                  <div class="col-6">
                    <CommonButton 
                      theme="secondary"
                      size="square"
                      class="w-100 d-flex flex-column align-items-center" 
                      @click="handleRefresh"
                      :disabled="isLoadingStats || isLoadingSystemStatus"
                    >
                      <i class="bi bi-arrow-clockwise mb-2 fs-4" :class="{ 'animate-spin': isLoadingStats || isLoadingSystemStatus }"></i>
                      <span>刷新面板</span>
                    </CommonButton>
                  </div>
                  <div class="col-6">
                    <CommonButton
                      theme="secondary"
                      size="square"
                      class="w-100 d-flex flex-column align-items-center" 
                      @click="activeTab = 'users'"
                    >
                      <i class="bi bi-people mb-2 fs-4"></i>
                      <span>查看用户</span>
                    </CommonButton>
                  </div>
                  <div class="col-6">
                    <CommonButton
                      theme="secondary"
                      size="square"
                      class="w-100 d-flex flex-column align-items-center" 
                      @click="handleExport"
                      :disabled="isExporting"
                    >
                      <i class="bi bi-cloud-download mb-2 fs-4"></i>
                      <span>{{ isExporting ? '处理中...' : '导出数据' }}</span>
                    </CommonButton>
                  </div>
                  <div class="col-6">
                    <CommonButton
                      theme="secondary"
                      size="square"
                      class="w-100 d-flex flex-column align-items-center"
                      @click="activeTab = 'logs'"
                    >
                      <i class="bi bi-journal-text mb-2 fs-4"></i>
                      <span>查看日志</span>
                    </CommonButton>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Class Distribution Summary -->
          <div class="col-md-4 mb-4">
            <div class="card h-100">
              <div class="card-body">
                <h6 class="card-title fw-bold mb-4">分类识别概况</h6>
                <div v-if="stats.class_distribution">
                  <div v-for="(count, className) in stats.class_distribution" :key="className" class="mb-3">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                      <span class="small fw-600">{{ className }}</span>
                      <span class="text-muted x-small">{{ count }}次</span>
                    </div>
                    <div class="gc-progress-container" style="height: 10px;">
                      <div
                        class="gc-progress-bar"
                        :class="getColorForClass(className)"
                        :style="{ width: `${(count / (getTotalCount() || 1)) * 100}%` }"
                      ></div>
                    </div>
                  </div>
                </div>
                <p v-else class="text-muted small">暂无类别统计数据</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Tab Content: Users -->
      <div v-reveal v-if="activeTab === 'users'" class="tab-pane hero-fade-in anim-delay-1">
        <div class="card">
          <div class="card-body">
            <h5 class="card-title mb-4">系统用户列表</h5>
            <div class="table-responsive">
              <table class="table table-hover">
                <thead>
                  <tr>
                    <th>UID</th>
                    <th>用户名</th>
                    <th>邮箱</th>
                    <th>角色</th>
                    <th>注册时间</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="user in users" :key="user.id">
                    <td>{{ user.id }}</td>
                    <td class="fw-bold">{{ user.username }}</td>
                    <td>{{ user.email }}</td>
                    <td>
                      <div class="d-flex flex-column gap-1 align-items-start">
                        <span class="role-label" :class="user.is_admin ? 'admin' : 'user'">
                          {{ user.is_admin ? '管理员' : '普通用户' }}
                        </span>
                        <span v-if="user.is_active === false" class="badge-red-rect">已禁用</span>
                      </div>
                    </td>
                    <td>{{ formatDate(user.created_at) }}</td>
                    <td>
                      <div class="d-flex gap-2">
                        <CommonButton theme="primary" size="sm" @click="openUserEditor(user)">编辑</CommonButton>
                        <CommonButton 
                          :theme="user.is_active === false ? 'success' : 'danger'" 
                          size="sm" 
                          :disabled="isSelfUser(user) || user.is_admin"
                          :title="user.is_admin ? '管理员不可禁用' : (isSelfUser(user) ? '不能禁用当前登录管理员' : '')"
                          @click="toggleUserStatus(user)"
                        >
                          {{ user.is_active === false ? '恢复' : '禁用' }}
                        </CommonButton>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      <!-- Tab Content: Logs -->
      <div v-reveal v-if="activeTab === 'logs'" class="tab-pane hero-fade-in anim-delay-1">
        <div class="card">
          <div class="card-body">
            <h5 class="card-title mb-4">系统操作日志</h5>
            <div class="table-responsive">
              <table class="table table-sm table-hover">
                <thead>
                  <tr>
                    <th>时间</th>
                    <th>类型</th>
                    <th>操作员</th>
                    <th>信息</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="log in logs" :key="log.id">
                    <td class="text-muted small">{{ formatDate(log.created_at) }}</td>
                    <td>
                      <span class="log-type" :class="log.log_type.toLowerCase()">
                        {{ log.log_type }}
                      </span>
                    </td>
                    <td>{{ log.username || '系统' }}</td>
                    <td class="text-wrap" style="max-width: 400px;">{{ log.message }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <!-- Pagination Shorthand -->
            <div class="d-flex justify-content-between align-items-center mt-4">
              <span class="small text-muted">共 {{ logPagination.total }} 条记录</span>
              <div class="btn-group gap-2">
                <CommonButton 
                  theme="secondary" 
                  size="sm"
                  :disabled="logPagination.current_page === 1"
                  @click="fetchLogs(logPagination.current_page - 1)"
                >
                  上一页
                </CommonButton>
                <CommonButton 
                  theme="secondary" 
                  size="sm"
                  :disabled="logPagination.current_page === logPagination.pages"
                  @click="fetchLogs(logPagination.current_page + 1)"
                >
                  下一页
                </CommonButton>
              </div>
            </div>
          </div>
        </div>
      </div>

    </div>

    <!-- User Edit Modal -->
    <transition name="fade">
      <div v-if="showUserModal" class="modal-backdrop-blur" @click.self="closeUserModal">
        <transition name="zoom-fade">
          <div v-reveal class="modal-container modal-profile card card-glass hero-fade-in">
            <CommonButton 
              theme="glass-dark" 
              circle 
              size="md" 
              class="modal-close-btn" 
              @click="closeUserModal" 
              aria-label="关闭"
            >
              <i class="bi bi-x-lg"></i>
            </CommonButton>
            <div class="modal-content-inner">
              <div class="bg-success" style="height: 6px; border-radius: 24px 24px 0 0;"></div>
              <AdminUserProfileModal
                v-if="selectedUser"
                :user="selectedUser"
                @close="closeUserModal"
                @updated="handleUserUpdated"
              />
            </div>
          </div>
        </transition>
      </div>
    </transition>

  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useApi } from '../composables/useApi'
import { useAuth } from '../composables/useAuth'
import PageHero from '@/components/PageHero.vue'
import CommonButton from '@/components/CommonButton.vue'
import AdminUserProfileModal from '@/components/AdminUserProfileModal.vue'
import '../styles/pages/admin.css'
import '../styles/components/progress.css'
import '../styles/components/table.css'
import '../styles/components/card.css'
import '../styles/components/modal.css'
import '../styles/components/common-button.css'

const { getAdminStats, getAdminSystemStatus, getAdminUsers, getAdminUserDetail, updateAdminUserStatus, getAdminLogs, exportAdminData } = useApi()
const { user: currentUser } = useAuth()

const activeTab = ref('overview')
const stats = ref({})
const users = ref([])
const logs = ref([])
const logPagination = ref({ total: 0, pages: 1, current_page: 1 })
const message = ref('')
const messageType = ref('danger')
const isLoadingStats = ref(false)
const isLoadingSystemStatus = ref(false)
const systemStatusItems = ref([])
const systemStatusError = ref('')
const isExporting = ref(false)
const actionNotice = ref('')
const noticeType = ref('')
let noticeTimer = null

// User Edit Modal State
const showUserModal = ref(false)
const selectedUser = ref(null)

const bodyScrollY = ref(0)

const fetchStats = async () => {
  isLoadingStats.value = true
  try {
    const result = await getAdminStats()
    if (result.stats) stats.value = result.stats
  } catch (err) {
    message.value = '获取统计数据失败'
  } finally {
    isLoadingStats.value = false
  }
}

const fetchSystemStatus = async () => {
  isLoadingSystemStatus.value = true
  systemStatusError.value = ''
  try {
    const result = await getAdminSystemStatus()
    systemStatusItems.value = Array.isArray(result.items) ? result.items : []
  } catch (err) {
    systemStatusItems.value = []
    systemStatusError.value = err.message || '获取系统运行状态失败'
  } finally {
    isLoadingSystemStatus.value = false
  }
}

const fetchOverview = async () => {
  await Promise.all([fetchStats(), fetchSystemStatus()])
}

const showNotice = (text, type = 'info') => {
  if (noticeTimer) clearTimeout(noticeTimer)
  actionNotice.value = text
  noticeType.value = type
  noticeTimer = setTimeout(() => {
    actionNotice.value = ''
    noticeType.value = ''
    noticeTimer = null
  }, 3000)
}

const handleRefresh = async () => {
  await fetchOverview()
  showNotice('仪表盘数据已刷新', 'success')
}

const handleExport = async () => {
  isExporting.value = true
  try {
    const data = await exportAdminData()
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `system_export_${new Date().toISOString().split('T')[0]}.json`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    showNotice('系统数据导出成功', 'success')
  } catch (err) {
    message.value = '导出数据失败: ' + err.message
  } finally {
    isExporting.value = false
  }
}

const lockBodyScroll = () => {
  bodyScrollY.value = window.pageYOffset || document.documentElement.scrollTop || 0
  document.body.classList.add('modal-open')
  document.body.style.top = `-${bodyScrollY.value}px`
  document.body.style.position = 'fixed'
  document.body.style.width = '100%'
}

const unlockBodyScroll = () => {
  const offsetY = bodyScrollY.value || 0
  const html = document.documentElement
  const prevScrollBehavior = html.style.scrollBehavior
  html.style.scrollBehavior = 'auto'
  document.body.classList.remove('modal-open')
  document.body.style.top = ''
  document.body.style.position = ''
  document.body.style.width = ''
  window.scrollTo(0, offsetY)
  requestAnimationFrame(() => {
    html.style.scrollBehavior = prevScrollBehavior
  })
}

const isSelfUser = (targetUser) => {
  return currentUser.value && targetUser && targetUser.id === currentUser.value.id
}

const openUserEditor = async (targetUser) => {
  if (!targetUser) return
  try {
    const result = await getAdminUserDetail(targetUser.id)
    const detail = result.user || targetUser
    selectedUser.value = detail
    showUserModal.value = true
    lockBodyScroll()
  } catch (err) {
    showNotice('获取用户详情失败', 'danger')
  }
}

const closeUserModal = () => {
  showUserModal.value = false
  selectedUser.value = null
  unlockBodyScroll()
}

const handleUserUpdated = (updatedUser) => {
  if (!updatedUser) return
  const idx = users.value.findIndex(u => u.id === updatedUser.id)
  if (idx !== -1) users.value[idx] = updatedUser
  showNotice('用户资料已更新', 'success')
}

const toggleUserStatus = async (targetUser) => {
  if (!targetUser) return
  const nextStatus = targetUser.is_active === false
  try {
    const result = await updateAdminUserStatus(targetUser.id, nextStatus)
    const updated = result.user
    if (updated) {
      const idx = users.value.findIndex(u => u.id === updated.id)
      if (idx !== -1) users.value[idx] = updated
    } else {
      targetUser.is_active = nextStatus
    }
    showNotice(nextStatus ? '用户已恢复' : '用户已禁用', 'success')
  } catch (err) {
    showNotice(err.message || '操作失败', 'danger')
  }
}

const fetchUsers = async () => {
  try {
    const result = await getAdminUsers()
    if (result.users) users.value = result.users
  } catch (err) {
    message.value = '获取用户列表失败'
  }
}

const fetchLogs = async (page = 1) => {
  try {
    const result = await getAdminLogs(page)
    if (result.logs) {
      logs.value = result.logs
      logPagination.value = {
        total: result.total,
        pages: result.pages,
        current_page: result.current_page
      }
    }
  } catch (err) {
    message.value = '获取操作日志失败'
  }
}

const getTotalCount = () => {
  if (!stats.value.class_distribution) return 1
  return Object.values(stats.value.class_distribution).reduce((a, b) => a + b, 0)
}

const getColorForClass = (className) => {
  const colorMap = {
    '可回收物': 'gc-bar-recyclable',
    '有害垃圾': 'gc-bar-harmful',
    '厨余垃圾': 'gc-bar-kitchen',
    '其他垃圾': 'gc-bar-other',
  }
  return colorMap[className] || 'gc-bar-recyclable'
}

const getProgressLevelClass = (confidence) => {
  if (confidence >= 0.9) return 'lvl-excellent'
  if (confidence >= 0.7) return 'lvl-high'
  if (confidence >= 0.4) return 'lvl-medium'
  return 'lvl-low'
}

const formatDate = (dateStr) => {
  if (!dateStr) return '-'
  // If the backend timestamp doesn't have Z, append it to treat as UTC
  const utcString = dateStr.endsWith('Z') ? dateStr : dateStr + 'Z'
  return new Date(utcString).toLocaleString('zh-CN')
}

// Watch tab changes to load data
watch(activeTab, (newTab) => {
  message.value = ''
  if (newTab === 'overview') fetchOverview()
  if (newTab === 'users') fetchUsers()
  if (newTab === 'logs') fetchLogs()
}, { immediate: true })
</script>
