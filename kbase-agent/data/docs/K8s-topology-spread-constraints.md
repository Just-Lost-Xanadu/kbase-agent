# Kubernetes · Pod 拓扑分布约束

你可以使用 拓扑分布约束（Topology Spread Constraints） 来控制 Pod 在集群内故障域之间的分布，例如区域（Region）、可用区（Zone）、节点和其他用户自定义拓扑域。这样做有助于实现高可用并提升资源利用率。

## 动机

假设你有一个最多包含二十个节点的集群，你想要运行一个自动扩缩的工作负载，请问要使用多少个副本？答案可能是最少 2 个 Pod，最多 15 个 Pod。当只有 2 个 Pod 时，你倾向于这 2 个 Pod 不要同时在同一个节点上运行：你所遭遇的风险是如果放在同一个节点上且单节点出现故障，可能会让你的工作负载下线。

除了这个基本的用法之外，还有一些高级的使用案例，能够让你的工作负载受益于高可用性并提高集群利用率。

随着你的工作负载扩容，运行的 Pod 变多，将需要考虑另一个重要问题。假设你有 3 个节点，每个节点运行 5 个 Pod。这些节点有足够的容量能够运行许多副本；但与这个工作负载互动的客户端分散在三个不同的数据中心（或基础设施可用区）。现在你可能不太关注单节点故障问题，但你会注意到延迟高于自己的预期，在不同的可用区之间发送网络流量会产生一些网络成本。

你决定在正常运营时倾向于将类似数量的副本调度到每个基础设施可用区，且你想要该集群在遇到问题时能够自愈。

## topologySpreadConstraints 字段

对于特定的 topologyKey 和 whenUnsatisfiable 值，只能有一个 topologySpreadConstraint。例如，如果你已经定义了一个 topologySpreadConstraint，其 topologyKey 为 "kubernetes.io/hostname"，whenUnsatisfiable 值为 "DoNotSchedule"，那么你在添加另一个 topologyKey 为 "kubernetes.io/hostname" 的 topologySpreadConstraint 时，whenUnsatisfiable 需要使用不同的值。

## 分布约束定义

在 Kubernetes v1.30 之前，minDomains 字段只有在启用 MinDomainsInPodTopologySpread 特性门控时才可用（自 v1.28 起默认启用）。在早期的 Kubernetes 集群中，此特性门控可能被显式禁用或此字段可能不可用。

不建议将 matchLabelKeys 与可能直接在 Pod 上更新的标签一起使用。即使你直接编辑了位于 matchLabelKeys 中指定的 Pod 标签，（也就是说，你编辑的是 Pod 而不是 Deployment），kube-apiserver 不会将标签更新反映到合并的 labelSelector 上。

借助 matchLabelKeys，你无需在变更 Pod 修订版本时更新 pod.spec。控制器或 Operator 只需要将不同修订版的标签键设为不同的值。例如，如果你正在配置一个 Deployment，则可以使用由 Deployment 控制器自动添加的、以 pod-template-hash 为键的标签来区分同一个 Deployment 的不同修订版。

matchLabelKeys 字段是 1.27 中默认启用的一个 Beta 级别字段。你可以通过禁用 MatchLabelKeysInPodTopologySpread 特性门控来禁用此字段。

在 v1.34 之前，matchLabelKeys 是隐式处理的。从 v1.34 开始，与 matchLabelKeys 对应的键值标签会被明确地合并到 labelSelector 中。你可以通过禁用 kube-apiserver 的 MatchLabelKeysInPodTopologySpreadSelectorMerge 特性门控来禁用此行为并恢复到之前的行为。

nodeAffinityPolicy 在 1.26 版本中进入 Beta 阶段，并在 1.33 版本中升级为 GA（正式可用）。该功能在 Beta 阶段默认启用，你可以通过禁用 NodeInclusionPolicyInPodTopologySpread 特性门控来禁用此字段。

nodeTaintsPolicy 在 1.26 版本中进入 Beta 阶段，并在 1.33 版本中升级为 GA（正式可用）。该功能在 Beta 阶段默认启用，你可以通过禁用 NodeInclusionPolicyInPodTopologySpread 特性门控来禁用此字段。

当 Pod 定义了不止一个 topologySpreadConstraint，这些约束之间是逻辑与的关系。kube-scheduler 会为新的 Pod 寻找一个能够满足所有约束的节点。

## 一致性

通常，如果你正使用一个工作负载控制器，例如 Deployment，则 Pod 模板会帮你解决这个问题。如果你混合不同的分布约束，则 Kubernetes 会遵循该字段的 API 定义；但是，该行为可能更令人困惑，并且故障排除也没那么简单。

你需要一种机制来确保拓扑域（例如云提供商区域）中的所有节点具有一致的标签。为了避免你需要手动为节点打标签，大多数集群会自动填充知名的标签，例如 kubernetes.io/hostname。检查你的集群是否支持此功能。

## 示例：一个拓扑分布约束

从此清单看，topologyKey: zone 意味着均匀分布将只应用于存在标签键值对为 zone: 的节点（没有 zone 标签的节点将被跳过）。如果调度器找不到一种方式来满足此约束，则 whenUnsatisfiable: DoNotSchedule 字段告诉该调度器将新来的 Pod 保持在 pending 状态。

## 示例：多个拓扑分布约束

在这种情况下，为了匹配第一个约束，新的 Pod 只能放置在可用区 B 中；而在第二个约束中，新来的 Pod 只能调度到节点 node4 上。该调度器仅考虑满足所有已定义约束的选项，因此唯一可行的选择是放置在节点 node4 上。

## 示例：有冲突的拓扑分布约束

如果你将 two-constraints.yaml（来自上一个示例的清单）应用到这个集群，你将看到 Pod mypod 保持在 Pending 状态。出现这种情况的原因为：为了满足第一个约束，Pod mypod 只能放置在可用区 B 中；而在第二个约束中，Pod mypod 只能调度到节点 node2 上。两个约束的交集将返回一个空集，且调度器无法放置该 Pod。

## 与节点亲和性和节点选择算符的相互作用

如果 Pod 定义了 spec.nodeSelector 或 spec.affinity.nodeAffinity，调度器将在偏差计算中跳过不匹配的节点。

## 示例：带节点亲和性的拓扑分布约束

而且你知道可用区 C 必须被排除在外。在这种情况下，可以按如下方式编写清单，以便将 Pod mypod 放置在可用区 B 上，而不是可用区 C 上。同样，Kubernetes 也会一样处理 spec.nodeSelector。

## 集群级别的默认约束

默认约束可以设置为调度方案中 PodTopologySpread 插件参数的一部分。约束的设置采用如前所述的 API，只是 labelSelector 必须为空。选择算符是根据 Pod 所属的 Service、ReplicaSet、StatefulSet 或 ReplicationController 来设置的。

## 内置默认约束

对于分布约束中所指定的拓扑键而言，PodTopologySpread 插件不会为不包含这些拓扑键的节点评分。这可能导致在使用默认拓扑约束时，其行为与原来的 SelectorSpread 插件的默认行为不同。

如果你的节点不会同时设置 kubernetes.io/hostname 和 topology.kubernetes.io/zone 标签，你应该定义自己的约束而不是使用 Kubernetes 的默认约束。

## 比较 podAffinity 和 podAntiAffinity

在 Kubernetes 中，Pod 间亲和性和反亲和性控制 Pod 彼此的调度方式（更密集或更分散）。

podAffinity: 吸引 Pod；你可以尝试将任意数量的 Pod 集中到符合条件的拓扑域中。

podAntiAffinity: 驱逐 Pod。如果将此设为 requiredDuringSchedulingIgnoredDuringExecution 模式，则只有单个 Pod 可以调度到单个拓扑域；如果你选择 preferredDuringSchedulingIgnoredDuringExecution，则你将丢失强制执行此约束的能力。

要实现更细粒度的控制，你可以设置拓扑分布约束来将 Pod 分布到不同的拓扑域下，从而实现高可用性或节省成本。这也有助于工作负载的滚动更新和平稳地扩展副本规模。

## 已知局限性

你可以通过使用感知 Pod 拓扑分布约束并感知整个拓扑域集的节点自动扩缩工具来解决此问题。

请确保 Pod 的标签与分布约束中的 labelSelector 相匹配。通常，Pod 应当能够匹配到它自己定义的拓扑分布约束选择算符。
