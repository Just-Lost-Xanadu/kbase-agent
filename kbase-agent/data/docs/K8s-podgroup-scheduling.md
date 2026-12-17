# Kubernetes · PodGroup 调度

标准的 Kubernetes 调度器按顺序逐个评估 Pod。当多个工作负载（例如机器学习训练作业）被并发提交时，这种顺序评估可能导致资源死锁。例如，两个相互竞争的工作负载可能各自调度了其 Pod 的一个子集，消耗了集群容量，但两个工作负载都没有足够的资源来完全启动。

PodGroup 调度周期将一组 Pod 作为单个单元进行评估。调度器尝试同时为组中的所有 Pod 寻找放置位置。如果它无法找到足够的资源来满足整个组的需求，则不会绑定任何 Pod。

此外，将组视为一个统一实体建立了一种基础架构，简化了其他基于组的调度特性的实现。

此特性依赖于 Workload API。确保在集群中启用了 GenericWorkload 特性门控以及 scheduling.k8s.io/v1alpha1 API 组。

## PodGroup 调度周期

为了支持将一组 Pod 一起调度，kube-scheduler 使用了 PodGroup 调度周期。调度器不再逐个处理 Pod 并将其阻塞在 WaitOnPermit 门控处，而是集体评估属于特定 PodGroup 的整个悬决 Pod 组。它不再为每个 Pod 执行单独的调度周期，而是评估整个组的可行性，随后直接进入绑定阶段。

此外，如果在其他 Pod 已经被调度后有新的 Pod 被添加到 PodGroup，该周期将在考虑已存在 Pod 的同时评估新 Pod。

通过使用这种单周期方法，调度器避免了低效的瓶颈，即部分调度的组在无限期等待其余组员适配的同时占用了集群容量。

## 放置调度算法

放置调度算法是一种替代的 PodGroup 调度算法，它使用调度插件来为所考虑的 PodGroup 寻找最优放置位置。用户可以通过使用和配置插件来使算法适应其特定需求。

## 阶段 1：候选放置生成

生成候选放置位置（节点子集，理论上可用于 PodGroup 分配），例如基于 PodGroup 的调度约束（可在 PodGroup 对象中定义）。

## 阶段 2：Pod 级别过滤和可行性检查

通过运行默认的 PodGroup 调度算法来验证每个提议的放置位置，查看 PodGroup 中所需数量的 Pod 是否能适配。如果可以，则该放置位置被标记为可行。

## 局限性

为了在整个周期内保持一致的行为，该算法要求属于单个 PodGroup 的所有 Pod 共享相同的 .spec.schedulerName。此要求在周期开始前进行验证，如果不满足此约束，PodGroup 将被拒绝。

## PodGroupScheduled

当调度周期成功时，该状况被设置为 True，原因为 Scheduled。对于 gang 策略的 PodGroup，这意味着至少放置了 minCount 个 Pod。

## DisruptionTarget

当调度器抢占 PodGroup 以便为更高优先级的 PodGroup 或 Pod 腾出空间时，它会将此状况设置为 True，原因为 PreemptionByScheduler。
