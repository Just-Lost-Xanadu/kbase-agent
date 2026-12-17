# Kubernetes · API 发起的驱逐

API 发起的驱逐将遵从你的 PodDisruptionBudgets 和 terminationGracePeriodSeconds 配置。

## 调用 Eviction API

policy/v1 版本的 Eviction 在 v1.22 以及更高的版本中可用，之前的发行版本使用 policy/v1beta1 版本。

## API 发起驱逐的工作原理

如果你想驱逐的 Pod 不属于有 PodDisruptionBudget 的工作负载，API 服务器总是返回 200 OK 并且允许驱逐。

## 解决驱逐被卡住的问题

在某些情况下，你的应用可能进入中断状态，在你干预之前，驱逐 API 总是返回 429 或 500。例如，如果 ReplicaSet 为你的应用程序创建了 Pod，但新的 Pod 没有进入 Ready 状态，就会发生这种情况。在最后一个被驱逐的 Pod 有很长的终止宽限期的情况下，你可能也会注意到这种行为。
