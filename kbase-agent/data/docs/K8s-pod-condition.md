# Kubernetes · Pod 状况

在 Kubernetes 中，许多对象都有状况（condition）。状况是对象所代表事物的实际状态某些方面的标记。Pod 有状况，Kubernetes Pod 状况是控制器（以及进行故障排除的人员）了解 Pod 健康状况的重要方面。

Pod 的阶段（phase）提供了 Pod 在其生命周期中所处位置的高级摘要，但单个值无法捕捉全貌。例如，Pod 可能处于 Running 阶段，但尚未准备好提供流量。Pod 状况通过独立跟踪 Pod 状态的多个方面来补充阶段，例如是否已调度、其容器是否就绪、是否正在进行调整大小，或者 Pod 是否即将由于污点而受到干扰。

## Pod 状况的结构

Pod 的状态（status）包括一个 PodConditions 数组，用于指示 Pod 是否已通过某些检查点。

## 内置 Pod 状况

生命周期状况：随着 Pod 经历其生命周期而设置，大致按此顺序：PodScheduled、PodReadyToStartContainers、Initialized、ContainersReady、Ready。

其他状况：响应特定操作或事件而设置：DisruptionTarget、PodResizePending、PodResizeInProgress。

## PodReadyToStartContainers

Pod 在节点上调度后，需要由 kubelet 准入并挂载任何所需的存储卷。这些阶段完成后，kubelet 与容器运行时（使用容器运行时接口（CRI））协作，为 Pod 设置运行时 Sandbox 并配置网络。PodReadyToStartContainers 状况会被添加到 Pod 的 status.conditions 字段。

运行时插件成功完成 Pod 的 sandbox 创建和网络配置后，kubelet 将 PodReadyToStartContainers 状况设置为 True。在 PodReadyToStartContainers 状况设置为 True 后，kubelet 可以开始拉取容器镜像并创建容器。

对于具有 Init 容器的 Pod，kubelet 在 Init 容器成功完成后（这发生在运行时插件成功创建 sandbox 和配置网络之后）将 Initialized 状况设置为 True。对于没有初始容器的 Pod，kubelet 在 sandbox 创建和网络配置开始之前将 Initialized 状况设置为 True。

## DisruptionTarget

EvictionByEvictionAPI: Pod 已被标记为使用 Kubernetes API 驱逐。

DeletionByPodGC: 绑定到不再存在的节点的 Pod 即将被 Pod 垃圾回收删除。

TerminationByKubelet: Pod 已被 kubelet 终止，原因是节点压力驱逐、节点体面关闭或为系统关键 Pod 进行抢占。

在所有其他干扰场景中，例如由于超过 Pod 容器限制而导致的驱逐，Pod 不会收到 DisruptionTarget 状况，因为干扰可能是由 Pod 引起的，并且会在重试时再次发生。

Pod 干扰可能会被中断。控制平面可能会重新尝试继续干扰同一个 Pod，但这不是保证的。因此，DisruptionTarget 状况可能会添加到 Pod，但该 Pod 可能实际上不会被删除。在这种情况下，一段时间后，Pod 干扰状况将被清除。

使用 Job（或 CronJob）时，你可能希望将这些 Pod 干扰状况用作 Job 的 Pod 失败策略的一部分。

## PodResizePending 和 PodResizeInProgress

如果请求的调整大小被 Deferred，kubelet 将定期重试调整大小，例如当另一个 Pod 被移除或缩容时。

## 增强 Pod 就绪

你的应用可以将额外的反馈或信号注入 Pod 的 .status；这称为增强 Pod 就绪。要使用此功能，请在 Pod 的 spec 中设置 readinessGates，以指定 kubelet 评估 Pod 就绪的其他状况列表。然后你实现或安装一个管理这些自定义状况的控制器，kubelet 使用该控制器作为额外输入来决定 Pod 是否就绪。

就绪门由 Pod 的 status.condition 字段的当前状态确定。如果 Kubernetes 在 Pod 的 status.conditions 字段中找不到这样的状况，则该状况的状态默认为 "False"。

## Pod 就绪的状态

当 Pod 的容器为 Ready 但至少缺少一个自定义状况或为 False 时，kubelet 将 Pod 的 Ready 状况设置为 status: "False" 及 reason: ReadinessGatesNotReady。
