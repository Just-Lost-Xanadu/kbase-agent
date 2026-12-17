# Kubernetes · 高级 Pod 配置

本页涵盖高级 Pod 配置主题，包括 PriorityClass、RuntimeClass、Pod 内的安全上下文，并介绍调度相关内容。

## PriorityClass

PriorityClass 允许你设置 Pod 相对于其他 Pod 的重要性。如果你为 Pod 分配了优先级类，Kubernetes 会根据你所指定的 PriorityClass 为该 Pod 设置 .spec.priority 字段（你不能直接设置 .spec.priority）。如果 Pod 无法被调度，且原因是资源不足，kube scheduler 会尝试抢占较低优先级的 Pod，以使较高优先级的 Pod 能够被调度。

PriorityClass 是一个集群级别的 API 对象，它将优先级类名称映射到一个整数优先级值。数值越大，优先级越高。

## RuntimeClass

RuntimeClass 允许你为 Pod 指定底层的容器运行时。当你需要为不同类型的 Pod 指定不同的容器运行时，例如需要不同的隔离级别或运行时特性时，这一机制非常有用。

## 示例 Pod

RuntimeClass 是一个集群级别的对象，表示在某些或所有节点上可用的容器运行时。

## Pod 和容器级别的安全上下文配置

Pod 规约中的 Security context 字段提供了对 Pod 和容器安全设置的精细化控制。

## Pod 范围的 securityContext

安全设置的某些方面适用于整个 Pod；对于其他方面，你可能希望设置一个默认值，而不允许容器级别的覆盖。

## Pod 亲和性与反亲和性

除了节点亲和性之外，你还可以基于节点上已运行的其他 Pod 的标签来限制 Pod 可以被调度到哪些节点。Pod 亲和性允许你指定规则，说明 Pod 应相对于其他 Pod 放置在何处。
