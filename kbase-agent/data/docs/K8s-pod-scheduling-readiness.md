# Kubernetes · Pod 调度就绪态

Pod 一旦创建就被认为准备好进行调度。Kubernetes 调度程序尽职尽责地寻找节点来放置所有待处理的 Pod。然而，在实际环境中，会有一些 Pod 可能会长时间处于"缺少必要资源"状态。这些 Pod 实际上以一种不必要的方式扰乱了调度器（以及 Cluster AutoScaler 这类下游的集成方）。

通过指定或删除 Pod 的 .spec.schedulingGates，可以控制 Pod 何时准备好被纳入考量进行调度。

## 配置 Pod schedulingGates

schedulingGates 字段包含一个字符串列表，每个字符串文字都被视为 Pod 在被认为可调度之前应该满足的标准。该字段只能在创建 Pod 时初始化（由客户端创建，或在准入期间更改）。创建后，每个 schedulingGate 可以按任意顺序删除，但不允许添加新的调度门控。

## 可观测性

指标 scheduler_pending_pods 带有一个新标签 "gated"，以区分 Pod 是否已尝试调度但被宣称不可调度，或明确标记为未准备好调度。你可以使用 scheduler_pending_pods{queue="gated"} 来检查指标结果。
