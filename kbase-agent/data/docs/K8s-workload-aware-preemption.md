# Kubernetes · 工作负载感知的抢占

在 v1.36 中，工作负载感知的抢占逻辑由 WorkloadAwarePreemption 特性门控控制。此特性门控在 v1.37 中被合并到 GenericWorkload 特性门控中。

工作负载感知的抢占引入了一种专门为 PodGroup 设计的抢占机制。当 PodGroup 无法被调度时，调度器会使用抢占逻辑，尝试使该 PodGroup 的调度成为可能。此方法仅在 PodGroup 调度期间使用，并替代给定 PodGroup 中 Pod 的默认抢占机制。

当此特性被启用时，调度器将 PodGroup 视为单个抢占者单元，而不是孤立地评估 PodGroup 中的各个 Pod。为了给组中悬决的 Pod 腾出空间，它会在整个集群中搜索被抢占者，并知道如何根据其他 PodGroup 的干扰模式将其作为被抢占者来处理和抢占。

此特性与编组调度耦合，并依赖于 Workload API。确保集群中启用了 [scheduling.k8s.io/v1beta1]API 组。

## 工作原理

当调度单个 Pod 时，适用默认的 Pod 抢占机制。在 v1.36 中，当调度器为单个 Pod 执行默认抢占并尝试抢占属于某个 PodGroup 的 Pod 时，它不会考虑该 PodGroup 的 priority 或 disruptionMode 字段。此限制不再适用于 v1.37。

## 豁免算法

如果对于每个 Pod，Filtering 都通过，则被抢占者的 Pod 保留在其节点上。

如果至少有一个 Pod 的 Filtering 失败，则被抢占者的 Pod 将从 CycleStates 和节点中移除。

在两种情况下，调度器都会将抢占者 Pod 从其节点上移除并调用其 Unreserve，以便下一次豁免尝试可以验证 PodGroup 的调度。然后调度器继续处理另一个潜在被抢占者，直到所有被抢占者都被处理完毕。

## CompositePodGroup 的抢占

当 CompositePodGroup 特性门控和 scheduling.k8s.io/v1alpha3 API 组启用时，工作负载感知的抢占也为 CompositePodGroup 提供支持。

底层的抢占机制与 PodGroup 相同——如果调度器需要释放容量来放置根 CompositePodGroup，它会对整个组层级进行抢占评估，而不是针对单个 Pod。

除了工作负载感知的抢占外，在 Pod 调度周期中，CompositePodGroup 也可以被默认 Pod 抢占选为被抢占者，与 PodGroup 和 Pod 并列。默认 Pod 抢占与工作负载感知的抢占共享被抢占者重要性层级逻辑，并尊重 CompositePodGroup 的 disruptionMode 字段。
