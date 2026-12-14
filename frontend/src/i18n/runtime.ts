/**
 * i18n 运行时桥接：
 * plugins/i18n.ts 依赖 api/client（拉远端字典），api/client 不能反向 import 插件，
 * 否则形成循环依赖。这里提供一个极简的可变 t 引用：
 * 插件创建 i18n 后调用 setI18nRuntimeT 注入，其余模块通过 tRuntime 取词。
 * 未注入时（极早期调用）返回 key 本身，不抛错。
 */

export type RuntimeT = (key: string, params?: Record<string, unknown>) => string

let runtimeT: RuntimeT = (key) => key

/** 由 plugins/i18n.ts 在创建 i18n 实例后调用注入 */
export function setI18nRuntimeT(t: RuntimeT): void {
  runtimeT = t
}

/** 供无法 import vue-i18n 上下文的模块（如 axios 拦截器）取词 */
export function tRuntime(key: string, params?: Record<string, unknown>): string {
  return runtimeT(key, params)
}
