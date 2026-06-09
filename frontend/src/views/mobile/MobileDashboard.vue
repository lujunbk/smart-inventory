<template>
  <div class="mobile-dashboard">
    <van-grid :column-num="2" clickable gutter="10">
      <van-grid-item icon="search" text="扫码查价" to="/m/price-scan" />
      <van-grid-item icon="scan" text="回收扫码" to="/m/recycle-scan" />
      <van-grid-item icon="records-o" text="待进货单" to="/m/purchases" />
      <van-grid-item icon="search" text="库存查询" to="/m/inventory" />
    </van-grid>

    <div class="quick-stats van-hairline--top-bottom">
      <van-cell-group title="系统概览" inset>
        <van-cell title="今日回收" value="加载中..." label="点击查看详情" is-link to="/recycles" />
        <van-cell title="待入库定单" value="加载中..." is-link to="/m/purchases" />
      </van-cell-group>
    </div>
  </div>
</template>

<script setup lang="ts">
// 这里后续可以添加统计数据的拉取逻辑
</script>

<style scoped>
.mobile-dashboard {
  padding-top: 10px;
}
.quick-stats {
  margin-top: 20px;
}
</style>
