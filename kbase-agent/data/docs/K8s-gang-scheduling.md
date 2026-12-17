# Kubernetes · 编组调度（Gang Scheduling）

编组调度（Gang Scheduling）确保一组 Pod 以 全有或全无（all-or-nothing） 的方式进行调度。如果集群无法容纳整个组（或某确定的最小 Pod 数量，由 minCount 指定），则不会将任何 Pod 绑定到节点上。

尽管调度器在初始放置阶段绝不会接纳少于所配置 minCount 的 Pod，但如果运行中的 Pod 后续被删除或驱逐，或者 minCount 要求被调高，已调度的 Pod 实际运行时数量可能会下降到该阈值之下。发生这种情况时，调度器只有在已调度的 Pod 与新可行的未调度 Pod 的合计数量达到或超过 minCount 时，才会放置额外的 Pod。

此特性依赖于 PodGroup API。确保在集群中启用 GenericWorkload 特性门控以及 scheduling.k8s.io/v1beta1API 组。

## 层级 Gang 调度与 CompositePodGroups

当启用 CompositePodGroup 特性门控和 scheduling.k8s.io/v1alpha3 时，Gang Scheduling 将其支持范围扩展到 CompositePodGroup。

## 分层仲裁（Hierarchical Quorum）

最终，一个根 CompositePodGroup 会被接纳进入活动调度队列，当且仅当其满足层级法定人数，并且至少存在一个属于其某个后代 PodGroup 的悬决 Pending Pod。

## 放置可行性

GangScheduling 插件的 PlacementFeasible 方法支持对 PodGroup 和 CompositePodGroup 进行评估。该方法会在调度周期开始子组评估之前，以及对 CompositePodGroup 的每一个子组评估完成之后被调度周期调用。

通过综合考虑已成功调度的子组数量以及本调度周期内尚未评估的子组数量，PlacementFeasible 会判断该组的策略约束是否仍然有达成的可能。如果 CompositePodGroup 的底层调度策略已经无法再被满足，调度周期便可以提前中止对该 CompositePodGroup 的评估。
