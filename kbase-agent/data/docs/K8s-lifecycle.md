# Kubernetes · CompositePodGroup 生命周期

CompositePodGroup 表示多级 PodGroup 层级结构中的一个非叶节点。与 PodGroup 资源不同，CompositePodGroup 资源不直接包含 Pod。相反，它们维护由后代 CompositePodGroup 和 PodGroup 对象构成的层级结构，并承载适用于其子组的调度策略。

## 属主关系与垃圾收集

一个 CompositePodGroup 对象及其后代 CompositePodGroup 和 PodGroup 资源，归属于创建它的工作负载控制器（通过 Kubernetes 的 ownerReferences 建立属主关系）。当拥有它的工作负载对象被删除时，级联垃圾收集会自动删除关联的组层级结构。

CompositePodGroup 名称在名字空间内必须唯一，且必须是合法的 DNS 子域名。

## 创建顺序

如果某个组引用的父 CompositePodGroup 不存在，或者某个 Pod 引用的 PodGroup 尚未创建，则调度器会暂缓调度，直到层级结构中的所有父资源都存在为止。
