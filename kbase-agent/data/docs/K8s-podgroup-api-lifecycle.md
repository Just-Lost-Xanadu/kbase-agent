# Kubernetes · PodGroup 生命周期

PodGroup 作为一个单元进行调度，并在 Pod 仍在运行时受到保护，防止提前删除。

## 所有权和生命周期

PodGroup 由创建它们的工作负载控制器（例如 Job）通过标准的 ownerReferences 拥有。当拥有对象被删除时，PodGroup 会自动被垃圾回收。

PodGroup 名称在名字空间内必须是唯一的，并且必须是有效的 DNS 子域名。

## 创建顺序

如果 PodGroup 包含一个指向不存在（或正在被删除）的 Workload 的 podGroupTemplateRef，API 服务器会拒绝 PodGroup 创建请求。引用的 Workload 必须在 PodGroup 创建之前存在。

如果 Pod 引用了不存在的 PodGroup，则该 Pod 保持 pending 状态。一旦 PodGroup 被创建，调度器会自动将 Pod 加入调度队列。

## 删除保护

当 PodGroup 的任何 Pod 仍在运行时，不能完全删除该 PodGroup。一个专门的 finalizer 确保在所有引用该 PodGroup 的 Pod 达到终止阶段（Succeeded 或 Failed）之前阻止删除。

## 控制器管理的 PodGroup 和用户管理的 PodGroup

在大多数情况下，工作负载控制器（例如 Job）自动创建 PodGroup（控制器管理）。控制器在创建时为每个 Pod 确定 podGroupName，类似于 DaemonSet 为每个 Pod 设置节点亲和性的方式。

如果你需要对命名和生命周期进行更多控制，可以直接创建 PodGroup 对象，并在 Pod 模板中自己设置 spec.schedulingGroup.podGroupName（用户管理）。这使你可以完全控制 PodGroup 的创建和命名。
