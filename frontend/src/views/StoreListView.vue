<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { storeApi, authApi } from '@/api'
import { ElMessage } from 'element-plus'
import { useStoreStore } from '@/stores/store'

const stores = ref<any[]>([])
const users = ref<any[]>([])
const loading = ref(false)
const storeStore = useStoreStore()
const activeTab = ref('stores')

// 门店弹窗
const dialogVisible = ref(false)
const dialogTitle = ref('新增门店')
const form = ref<any>({
  id: undefined,
  name: '',
  address: '',
  phone: '',
  contact: '',
  is_default: false,
  manager_ids: []
})
const submitting = ref(false)

// 用户编辑弹窗
const userDialogVisible = ref(false)
const userForm = ref<any>({
  id: undefined,
  username: '',
  role: '',
  status: 1,
  note: '',
  password: ''
})
const userSubmitting = ref(false)

async function fetchUsers() {
  try {
    const data: any = await authApi.getUsers()
    users.value = data
  } catch (error) {
    console.error('获取用户列表失败:', error)
  }
}

async function fetchStores() {
  loading.value = true
  try {
    const data: any = await storeApi.getList()
    stores.value = data
  } finally {
    loading.value = false
  }
}

function handleAdd() {
  dialogTitle.value = '新增门店'
  form.value = {
    id: undefined,
    name: '',
    address: '',
    phone: '',
    contact: '',
    is_default: false,
    manager_ids: []
  }
  dialogVisible.value = true
}

function handleEdit(row: any) {
  dialogTitle.value = '编辑门店'
  form.value = { 
    ...row, 
    manager_ids: row.managers?.map((m: any) => m.id) || []
  }
  dialogVisible.value = true
}

async function handleSubmit() {
  submitting.value = true
  try {
    if (form.value.id) {
      await storeApi.update(form.value.id, form.value)
      ElMessage.success('更新成功')
    } else {
      await storeApi.create(form.value)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    fetchStores()
    storeStore.fetchStores() // 同步更新全局状态
  } finally {
    submitting.value = false
  }
}

async function handleUserEdit(row: any) {
  userForm.value = {
    id: row.id,
    username: row.username,
    role: row.role,
    status: row.status,
    note: row.note || '',
    password: '' // 密码留空表示不修改
  }
  userDialogVisible.value = true
}

async function handleUserSubmit() {
  userSubmitting.value = true
  try {
    const updateData = { ...userForm.value }
    if (!updateData.password) {
      delete updateData.password
    }
    await authApi.updateUser(updateData.id, updateData)
    ElMessage.success('用户更新成功')
    userDialogVisible.value = false
    fetchUsers()
  } finally {
    userSubmitting.value = false
  }
}

onMounted(() => {
  fetchStores()
  fetchUsers()
})
</script>

<template>
  <div class="store-view">
    <div class="page-header">
      <div class="header-info">
        <h1 class="view-title">门店管理</h1>
        <p class="view-subtitle">管理门店基本信息及系统成员账户</p>
      </div>
      <el-button 
        v-if="activeTab === 'stores'"
        type="primary" 
        size="large" 
        icon="Plus" 
        @click="handleAdd" 
        class="add-btn"
      >
        增加门店
      </el-button>
    </div>

    <el-tabs v-model="activeTab" class="modern-tabs">
      <el-tab-pane label="门店列表" name="stores">
        <el-card shadow="never" class="table-card">
          <el-table v-loading="loading" :data="stores" border style="width: 100%" class="modern-table">
            <el-table-column prop="id" label="ID" width="80" align="center" />
            <el-table-column prop="name" label="门店名称" min-width="150" />
            <el-table-column prop="address" label="地址" min-width="200" show-overflow-tooltip />
            <el-table-column prop="contact" label="联系人" width="120" />
            <el-table-column prop="phone" label="联系电话" width="150" />
            <el-table-column label="管理员" min-width="150">
              <template #default="{ row }">
                <div class="manager-tags">
                  <el-tag 
                    v-for="manager in row.managers" 
                    :key="manager.id" 
                    size="small" 
                    class="mr-1 mb-1"
                    type="warning"
                    effect="plain"
                  >
                    {{ manager.username }}
                  </el-tag>
                  <span v-if="!row.managers?.length" class="text-gray text-xs">未设置</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="is_default" label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.is_default" type="success" effect="dark" round size="small">默认</el-tag>
                <el-tag v-else type="info" round size="small">普通</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120" fixed="right" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <el-tab-pane label="用户管理" name="users">
        <el-card shadow="never" class="table-card">
          <el-table v-loading="loading" :data="users" border style="width: 100%" class="modern-table">
            <el-table-column prop="id" label="ID" width="80" align="center" />
            <el-table-column prop="username" label="用户名" min-width="150" />
            <el-table-column prop="role" label="角色" width="120" align="center">
              <template #default="{ row }">
                <el-tag :type="row.role === 'super_admin' ? 'warning' : (row.role === 'admin' ? 'danger' : (row.role === 'operator' ? 'primary' : 'info'))" size="small">
                  {{ row.role === 'super_admin' ? '超级管理员' : (row.role === 'admin' ? '管理员' : (row.role === 'operator' ? '操作员' : '查看者')) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
                  {{ row.status === 1 ? '启用' : '禁用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="所属门店" min-width="200">
              <template #default="{ row }">
                <div class="store-tags">
                  <el-tag 
                    v-for="store in row.managed_stores" 
                    :key="store.id" 
                    size="small" 
                    class="mr-1 mb-1"
                    type="success"
                    effect="light"
                  >
                    {{ store.name }}
                  </el-tag>
                  <span v-if="!row.managed_stores?.length" class="text-gray-400 text-xs">-</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="note" label="备注" min-width="150" show-overflow-tooltip />
            <el-table-column prop="create_time" label="创建日期" width="180">
              <template #default="{ row }">
                {{ new Date(row.create_time).toLocaleString() }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100" fixed="right" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="handleUserEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>
 
    <!-- 用户编辑弹窗 -->
    <el-dialog
      v-model="userDialogVisible"
      title="编辑用户信息"
      width="450px"
      class="modern-dialog"
      append-to-body
    >
      <el-form :model="userForm" label-width="80px" class="modern-form">
        <el-form-item label="用户名" required>
          <el-input v-model="userForm.username" placeholder="请输入用户名" />
        </el-form-item>
        <el-form-item label="角色" required>
          <el-select v-model="userForm.role" style="width: 100%">
            <el-option label="超级管理员" value="super_admin" />
            <el-option label="管理员" value="admin" />
            <el-option label="操作员" value="operator" />
            <el-option label="查看者" value="viewer" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="userForm.status">
            <el-radio :value="1">启用</el-radio>
            <el-radio :value="0">禁用</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="userForm.password" type="password" show-password placeholder="不修改请留空" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="userForm.note" type="textarea" :rows="3" placeholder="添加备注信息" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="userDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="userSubmitting" @click="handleUserSubmit">
            提交
          </el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="500px"
      class="modern-dialog"
      append-to-body
    >
      <el-form :model="form" label-width="100px" class="modern-form">
        <el-form-item label="门店名称" required>
          <el-input v-model="form.name" placeholder="请输入门店名称" />
        </el-form-item>
        <el-form-item label="地址">
          <el-input 
            v-model="form.address" 
            type="textarea" 
            :rows="3" 
            placeholder="请输入门店地址" 
          />
        </el-form-item>
        <el-form-item label="联系人">
          <el-input v-model="form.contact" placeholder="请输入联系人" />
        </el-form-item>
        <el-form-item label="联系电话">
          <el-input v-model="form.phone" placeholder="请输入联系电话" />
        </el-form-item>
        <el-form-item label="管理员">
          <el-select
            v-model="form.manager_ids"
            multiple
            placeholder="请选择门店管理员"
            style="width: 100%"
          >
            <el-option
              v-for="user in users"
              :key="user.id"
              :label="user.username"
              :value="user.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="默认门店">
          <el-switch v-model="form.is_default" />
          <span class="hint-text ml-2">设置为默认门店后，其他门店将取消默认</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">
            确定
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.store-view {
  padding: 24px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 32px;
}

.view-title {
  font-size: 28px;
  font-weight: 800;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.view-subtitle {
  color: var(--text-secondary);
  font-size: 14px;
}

.table-card {
  border-radius: 12px;
  border: none;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.04);
}

.hint-text {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-left: 10px;
}

.modern-dialog :deep(.el-dialog__header) {
  padding: 24px;
  border-bottom: 1px solid #f1f5f9;
  margin-right: 0;
}

.modern-dialog :deep(.el-dialog__body) {
  padding: 32px 24px;
}

.modern-tabs {
  margin-bottom: 24px;
}

.modern-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
  background-color: #f1f5f9;
}

.modern-tabs :deep(.el-tabs__active-bar) {
  height: 3px;
  border-radius: 3px;
  background: var(--primary-gradient);
}

.modern-tabs :deep(.el-tabs__item) {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-tertiary);
  padding: 0 24px;
  height: 50px;
  line-height: 50px;
}

.modern-tabs :deep(.el-tabs__item.is-active) {
  color: var(--primary-color);
}
</style>
