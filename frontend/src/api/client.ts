import axios from 'axios'

import { FRONTEND_UPLOAD_MAX_MB } from '@/utils/attachmentUpload'

import { tRuntime } from '@/i18n/runtime'

import {
  resetSessionRedirectFlag,
  scheduleSessionExpiredRedirect,
  shouldRedirectOn401,
} from '@/utils/sessionRedirect'



export const api = axios.create({

  baseURL: '/api/v1',

  withCredentials: true,

  timeout: 30000,

})



api.interceptors.response.use(

  (res) => {

    resetSessionRedirectFlag()

    return res

  },

  async (err) => {

    if (err.response?.status === 401) {

      const url = String(err.config?.url || '')

      // 登录/验证码等认证接口也会返回 401（如账号密码错误），不应当成会话过期
      if (shouldRedirectOn401(url)) {

        try {

          const { useAuthStore } = await import('@/stores/auth')

          const auth = useAuthStore()

          auth.user = null

          auth.loaded = true

        } catch {

          /* ignore */

        }

        scheduleSessionExpiredRedirect('session_expired')

        // 文案走 i18n 运行时桥：login.session_expired 已在词典中（client bundle + 后端种子）
        return Promise.reject(new Error(tRuntime('login.session_expired')))

      }

      const msg = err.response?.data?.message || err.message || tRuntime('common.request_failed')

      return Promise.reject(new Error(msg))

    }

    if (err.response?.status === 413) {

      return Promise.reject(new Error(tRuntime('common.file_too_large', { max: FRONTEND_UPLOAD_MAX_MB })))

    }

    const msg = err.response?.data?.message || err.message || tRuntime('common.request_failed')

    return Promise.reject(new Error(msg))

  },

)



export interface ApiResponse<T = unknown> {

  ok: boolean

  data: T

  message: string

  code?: string

}


