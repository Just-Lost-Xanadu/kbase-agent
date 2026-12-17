# Kubernetes · 节点关闭

在 Kubernetes 集群中，节点可以按计划的体面方式关闭，也可能因断电或其他某些外部原因被意外关闭。如果节点在关闭之前未被排空，则节点关闭可能会导致工作负载失败。节点可以体面关闭或非体面关闭。

Debian 的 unattended-upgrades 软件包在其默认配置下会与节点体面关闭功能冲突。如果你使用 unattended-upgrades 的默认配置（该配置会自定义服务器关机宽限期），则 kubelet 将无法获取处理关闭事件所需的锁。

当 shutdownGracePeriod 值大于 30 秒时会发生此问题。为避免这种情况，你可以通过将 /etc/systemd/logind.conf.d/unattended-upgrades-logind-maxdelay.conf 设置为指向 /dev/null 的符号链接，来抑制 unattended-upgrades 的部分配置。

## 节点体面关闭

在节点终止期间，kubelet 保证 Pod 遵从常规的 Pod 终止流程，且不接受新的 Pod（即使这些 Pod 已经绑定到该节点）。

## 启用节点体面关闭

在 Linux 上，节点体面关闭特性受 GracefulNodeShutdown 特性门控控制，此特性在 1.21 版本中默认启用。

节点体面关闭特性依赖于 systemd，因为它要利用 systemd 抑制器锁机制，在给定的期限内延迟节点关闭。

在 Windows 上，节点体面关闭特性受 WindowsGracefulNodeShutdown 特性门控控制，此特性在 1.32 版本中作为 Alpha 特性引入，在 1.34 版本中变为 Beta 并且默认启用。

此服务会使用一个注册的服务控制处理程序函数将 preshutdown 事件延迟一段时间。

在启用 Windows 节点体面关闭特性但 kubelet 未作为 Windows 服务运行的情况下，kubelet 将继续运行而不会失败。但是，kubelet 将在日志中记录一个错误，表明它需要作为一个 Windows 服务来运行。

## 配置节点体面关闭

注意，默认情况下，下面描述的两个配置选项，shutdownGracePeriod 和 shutdownGracePeriodCriticalPods 都是被设置为 0 的，因此不会激活节点体面关闭特性。要激活此功能特性，这两个选项要适当配置，并设置为非零值。

一旦 kubelet 收到节点关闭的通知，就会在节点上设置一个 NotReady 状况，并将 reason 设置为 "node is shutting down"。kube-scheduler 会重视此状况，不将 Pod 调度到受影响的节点上；其他第三方调度程序也应当遵循相同的逻辑。这意味着新的 Pod 不会被调度到该节点上，因此不会有新 Pod 启动。

如果检测到节点关闭正在进行中，kubelet 也会在 PodAdmission 阶段拒绝 Pod，即使是该 Pod 带有 node.kubernetes.io/not-ready:NoSchedule 的容忍度，也不会在此节点上启动。

当 kubelet 通过 API 在其 Node 上设置该状况时，kubelet 也开始终止在本地运行的所有 Pod。

指定节点应延迟关闭的总持续时间。这是 Pod 体面终止的时间总和，不区分常规 Pod 还是关键 Pod。

在节点关闭期间指定用于终止关键 Pod 的持续时间。该值应小于 shutdownGracePeriod。

在某些情况下，节点终止过程会被系统取消（或者可能由管理员手动取消）。无论哪种情况下，节点都将返回到 Ready 状态。然而，已经开始终止进程的 Pod 将不会被 kubelet 恢复，需要被重新调度。

例如，如果设置了 shutdownGracePeriod=30s 和 shutdownGracePeriodCriticalPods=10s，则 kubelet 将延迟 30 秒关闭节点。在关闭期间，将保留前 20（30 - 10）秒用于体面终止常规 Pod，而保留最后 10 秒用于终止关键 Pod。

## 基于 Pod 优先级的节点体面关闭

为了在节点体面关闭期间提供更多的灵活性，尤其是处理关闭期间的 Pod 排序问题，节点体面关闭机制能够关注 Pod 的 PriorityClass 设置，前提是你已经在集群中启用了此功能特性。此特性允许集群管理员基于 Pod 的优先级类（Priority Class）显式地定义节点体面关闭期间 Pod 的处理顺序。

前文所述的节点体面关闭特性能够分两个阶段关闭 Pod，首先关闭的是非关键的 Pod，之后再处理关键 Pod。如果需要显式地以更细粒度定义关闭期间 Pod 的处理顺序，需要一定的灵活度，这时可以使用基于 Pod 优先级的体面关闭机制。

当节点体面关闭能够处理 Pod 优先级时，节点体面关闭的处理可以分为多个阶段，每个阶段关闭特定优先级类的 Pod。可以配置 kubelet 按确切的阶段处理 Pod，且每个阶段可以独立设置关闭时间。

在上面这个场景中，优先级类为 custom-class-b 的 Pod 会与优先级类为 custom-class-c 的 Pod 在关闭时按相同期限处理。

如果在特定的范围内不存在 Pod，则 kubelet 不会等待对应优先级范围的 Pod。kubelet 会直接跳到下一个优先级数值范围进行处理。

使用此功能特性需要启用 GracefulNodeShutdownBasedOnPodPriority 特性门控，并将 kubelet 配置中的 shutdownGracePeriodByPodPriority 设置为期望的配置，其中包含 Pod 的优先级类数值以及对应的关闭期限。

在节点体面关闭期间考虑 Pod 优先级的能力是作为 Kubernetes v1.23 中的 Alpha 特性引入的。在 Kubernetes 中此特性处于 Beta 阶段，默认启用。

kubelet 子系统中会生成 graceful_shutdown_start_time_seconds 和 graceful_shutdown_end_time_seconds 度量指标以便监视节点关闭行为。

## 处理节点非体面关闭

节点关闭的操作可能无法被 kubelet 的节点关闭管理器检测到，或是因为该命令没有触发 kubelet 所使用的抑制器锁机制，或是因为用户错误，即 ShutdownGracePeriod 和 ShutdownGracePeriodCriticalPod 配置不正确。请参考以上节点体面关闭部分了解更多详细信息。

当某节点关闭但 kubelet 的节点关闭管理器未检测到这一事件时，在那个已关闭节点上、属于 StatefulSet 的 Pod 将停滞于终止状态，并且不能移动到新的运行节点上。这是因为已关闭节点上的 kubelet 已不存在，亦无法删除 Pod，因此 StatefulSet 无法创建同名的新 Pod。如果 Pod 使用了卷，则 VolumeAttachments 无法从原来的已关闭节点上删除，因此这些 Pod 所使用的卷也无法挂接到新的运行节点上。最终，那些以 StatefulSet 形式运行的应用无法正常工作。如果原来的已关闭节点被恢复，kubelet 将删除 Pod，新的 Pod 将被在不同的运行节点上创建。如果原来的已关闭节点没有被恢复，那些在已关闭节点上的 Pod 将永远滞留在终止状态。

## 存储超时强制解除挂接

在任何情况下，当 Pod 未能在 6 分钟内删除成功，如果节点当时不健康，Kubernetes 将强制解除挂接正在被卸载的卷。任何运行在使用了强制解除挂接卷的节点之上的工作负载，都将违反 CSI 规范，该规范指出 ControllerUnpublishVolume"必须在调用卷上的所有 NodeUnstageVolume 和 NodeUnpublishVolume 执行且成功后被调用"。在这种情况下，相关节点上的卷可能会遇到数据损坏。

可以通过在 kube-controller-manager 中设置 disable-force-detach-on-timeout 配置字段来禁用超时时存储强制解除挂接。禁用超时强制解除挂接特性意味着，托管在异常超过 6 分钟的节点上的卷将不会保留其关联的 VolumeAttachment。
