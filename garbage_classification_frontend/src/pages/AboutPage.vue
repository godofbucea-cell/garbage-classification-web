<template>
  <div class="about-page-wrapper">
    <!-- Hero Section -->
    <PageHero
      title="关于项目"
      subtitle="基于 YOLO26m 的四分类垃圾检测系统"
      ctaText="开始了解"
      ctaLink="#project-overview"
    />

    <!-- Main Content -->
    <div class="about-content">
        <!-- 项目概述 -->
        <h2 v-reveal id="project-overview" class="section-title hero-fade-in anim-delay-1">项目概述</h2>
        <div class="about-guide-card overview-card">
          <div class="about-card-content overview-split">
            <div class="overview-image">
              <img src="@/assets/dataset-four-class.jpg" alt="四类垃圾训练数据代表样本" />
            </div>
            <div class="overview-text">
              <p>
                本系统采用训练完成的 YOLO26m 目标检测模型，对摄像头画面中的垃圾进行定位与四分类识别。连续帧结果稳定后，系统会自动保存快照和检测记录，为正确分类提供直观、可追溯的指引。
              </p>
            </div>
          </div>
        </div>

        <!-- 主要功能 -->
        <h2 v-reveal class="section-title hero-fade-in anim-delay-1">主要功能</h2>
        <div class="about-guide-card features-card">
          <div class="about-card-content features-split">
            <div class="features-text">
              <p>
                系统支持浏览器摄像头实时预览与检测框叠加。通过稳定帧确认和事件去重，只保存有效识别事件，避免同一物品连续写入重复记录。用户可随时回看带快照的历史记录，管理员也可继续使用原有统计、用户与日志管理功能。
              </p>
            </div>
            <div class="features-image">
              <img src="@/assets/model-predictions.jpg" alt="模型在验证集上的检测框与置信度结果" />
            </div>
          </div>
        </div>

        <!-- 技术架构 -->
        <h2 v-reveal class="section-title hero-fade-in anim-delay-1">技术架构</h2>
        <div class="about-guide-card tech-card">
          <div class="about-card-content tech-split">
            <div class="tech-image">
              <img src="@/assets/training-metrics.jpg" alt="YOLO26m 训练曲线、PR 曲线与归一化混淆矩阵" />
            </div>
            <div class="tech-text">
              <p>
                系统采用现代化的全栈技术架构构建。后端基于 Flask、SQLAlchemy 与 Ultralytics YOLO26m，前端使用 Vue 3、Vite 和 Bootstrap 5，数据层继续使用 SQLite。训练数据融合、YOLO 标注、训练脚本、模型权重和训练结果均已纳入项目，便于复现与迭代。
              </p>
            </div>
          </div>
        </div>

        <!-- 分类体系 -->
        <h2 v-reveal class="section-title hero-fade-in anim-delay-1">分类体系</h2>
        
        <div class="row g-4">
          <!-- 可回收物 -->
          <div class="col-lg-6">
            <div class="guide-card recyclable">
              <div class="guide-header d-flex justify-content-center align-items-center">
                <i class="bi bi-recycle" style="font-size: 30px;"></i>
                <h5>可回收垃圾</h5>
              </div>
              <div class="guide-content">
                  <p class="main-desc">
                      涵盖生活中具有再生价值的<strong>纸类、塑料、玻璃、金属及纺织品</strong>。这些物品通过循环再生系统，可重新转化为生产原料，是实现绿色可持续发展的核心资源。
                  </p>
                  <div class="example-section">
                      <div class="example-title">
                      <i class="bi bi-lightbulb-fill"></i> 训练数据示例
                      </div>
                      
                      <div class="example-row">
                      <span class="category-label">容器</span>
                      <span class="item-tags">瓶子、养乐多</span>
                      </div>
                      <div class="example-row">
                      <span class="category-label">金属</span>
                      <span class="item-tags">易拉罐</span>
                      </div>
                      <div class="example-row">
                      <span class="category-label">纸制品</span>
                      <span class="item-tags">纸杯</span>
                      </div>
              </div>
              </div>
            </div>
          </div>

          <!-- 有害垃圾 -->
          <div class="col-lg-6">
          <div class="guide-card harmful">
              <div class="guide-header d-flex justify-content-center align-items-center">
              <i class="bi bi-radioactive" style="font-size: 30px;"></i>
              <h5>有害垃圾</h5>
              </div>
              <div class="guide-content">
              <p class="main-desc">
                  指对人体健康或自然环境造成<strong>直接或潜在危害</strong>的生活废弃物。此类物品必须经过特殊安全处理，严禁随意丢弃，以防止重金属或有毒物质渗入土壤与水源。
              </p>

              <div class="example-section">
                  <div class="example-title">
                  <i class="bi bi-shield-exclamation"></i> 训练数据示例
                  </div>
                  
                  <div class="example-row">
                  <span class="category-label">药品</span>
                  <span class="item-tags">肠胃药、感冒药、药丸</span>
                  </div>
                  <div class="example-row">
                  <span class="category-label">电池</span>
                  <span class="item-tags">电池</span>
                  </div>
                  <div class="example-row">
                  <span class="category-label">药品包装</span>
                  <span class="item-tags">药板</span>
                  </div>
              </div>
              </div>
          </div>
          </div>

          <!-- 厨余垃圾 -->
          <div class="col-lg-6">
          <div class="guide-card kitchen">
              <div class="guide-header d-flex justify-content-center align-items-center">
              <i class="bi bi-egg-fried" style="font-size: 30px;"></i>
              <h5>厨余垃圾</h5>
              </div>
              <div class="guide-content">
              <p class="main-desc">
                  指居民日常生活及食品加工中产生的<strong>易腐烂生物质</strong>废弃物。通过生物技术处理，这些垃圾可转化为高品质的有机肥料或生物油脂，实现大自然循环。
              </p>

              <div class="example-section">
                  <div class="example-title">
                  <i class="bi bi-moisture"></i> 训练数据示例
                  </div>
                  
                  <div class="example-row">
                  <span class="category-label">根茎类</span>
                  <span class="item-tags">白萝卜、胡萝卜、土豆</span>
                  </div>
                  <div class="example-row">
                  <span class="category-label">果蔬类</span>
                  <span class="item-tags">小米椒、西红柿</span>
                  </div>
              </div>
              </div>
          </div>
          </div>

          <!-- 其他垃圾 -->
          <div class="col-lg-6">
          <div class="guide-card other">
              <div class="guide-header d-flex justify-content-center align-items-center">
              <i class="bi bi-trash" style="font-size: 30px;"></i>
              <h5>其他垃圾</h5>
              </div>
              <div class="guide-content">
              <p class="main-desc">
                  指除可回收物、有害垃圾、厨余垃圾以外的<strong>其他生活废弃物</strong>。此类垃圾通常采取卫生填埋或焚烧发电等方式处理，能有效减少环境污染并转化部分能源。
              </p>

              <div class="example-section">
                  <div class="example-title">
                  <i class="bi bi-info-circle-fill"></i> 训练数据示例
                  </div>
                  
                  <div class="example-row">
                  <span class="category-label">陶瓷</span>
                  <span class="item-tags">瓷片</span>
                  </div>
                  <div class="example-row">
                  <span class="category-label">石材</span>
                  <span class="item-tags">鹅卵石</span>
                  </div>
                  <div class="example-row">
                  <span class="category-label">建材</span>
                  <span class="item-tags">砖头</span>
                  </div>
              </div>
              </div>
          </div>
          </div>
        </div>

        <!-- 联系我们 -->
        <h2 v-reveal class="section-title hero-fade-in anim-delay-1">联系我们</h2>
        <div v-reveal class="contact-important-card hero-fade-in">
          <h3 class="contact-card-title">
            <i class="bi bi-chat-dots-fill text-danger me-2"></i>如有问题或建议，欢迎联系
          </h3>
          
          <div class="row g-5 justify-content-center">
            <!-- Email -->
            <div v-reveal class="col-6 hero-fade-in anim-delay-1">
              <div class="contact-item">
                <div class="contact-icon-box bg-white">
                  <i class="bi bi-envelope-fill text-primary"></i>
                </div>
                <h6>Email</h6>
                <p>xxx</p>
              </div>
            </div>

            <!-- Phone -->
            <div v-reveal class="col-6 hero-fade-in anim-delay-2">
              <div class="contact-item">
                <div class="contact-icon-box bg-white">
                  <i class="bi bi-telephone-fill text-success"></i>
                </div>
                <h6>Phone</h6>
                <p>xxx</p>
              </div>
            </div>
          </div>

          <!-- Toggle Button -->
          <div v-reveal class="hero-fade-in d-flex justify-content-center mt-5">
            <CommonButton 
              @click="toggleContact" 
              theme="gold"
              size="md"
            >
              {{ isContactExpanded ? '取消联系' : '立即联系' }}
            </CommonButton>
          </div>

          <!-- Expandable Image Section -->
          <transition name="expand">
            <div v-if="isContactExpanded" class="contact-expand-section mt-4 text-center">
              <div class="qr-container">
                <img src="@/assets/qr-code.jpg" alt="Contact QR Code" class="contact-qr-img" />
              </div>
            </div>
          </transition>
        </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue';
import CommonButton from '@/components/CommonButton.vue';
import PageHero from '@/components/PageHero.vue';
import '../styles/pages/about.css';
import '../styles/components/entrance-reveal.css';

// Contact expansion state
const isContactExpanded = ref(false);

const toggleContact = () => {
  isContactExpanded.value = !isContactExpanded.value;
};
</script>
