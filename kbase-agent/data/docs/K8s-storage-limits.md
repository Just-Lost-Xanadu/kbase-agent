# Kubernetes · 特定于节点的卷数限制

谷歌、亚马逊和微软等云供应商通常对可以挂接到节点的卷数量进行限制。Kubernetes 需要尊重这些限制。否则，在节点上调度的 Pod 可能会卡住去等待卷的挂接。

## 可变的 CSI 节点可分配数

CSI 驱动可以在运行时动态调整可以挂载到 Node 的最大卷数量。这提高了调度准确性，并减少了由于资源可用性变化导致的 Pod 调度失败。

## 定期更新

kubelet 将使用 nodeAllocatableUpdatePeriodSeconds 中指定的时间间隔，定期调用相应的 CSI 驱动的 NodeGetInfo 端点来刷新可挂接卷的最大数量。此字段允许的最小值为 10 秒。

如果卷挂载操作失败并返回 ResourceExhausted 错误（gRPC 代码 8），Kubernetes 会立即触发对此节点可分配卷数量的更新。此外，kubelet 会将受影响的 Pod 标记为 Failed，从而使它们的控制器处理重新创建。这防止了 Pod 无限期地停留在 ContainerCreating 状态。

## 防止在未安装 CSI 驱动程序的情况下放置 Pod

VolumeLimitScaling 特性门控在 Kubernetes v1.37 中默认启用。

然而，要在缺少 CSI 驱动的节点上阻止 Pod 调度，需要通过 CSIDriver 对象的 spec.preventPodSchedulingIfMissing 字段显式启用。

preventPodSchedulingIfMissing 字段默认为 false，如果你不希望 Pod 被调度到缺少 CSI 驱动的节点上，必须将其设置为 true。之所以默认设为 false，是出于向后兼容的考虑，同时也是为了兼容 Cluster Autoscaler，因为后者在自动扩缩阶段可能无法感知 CSI 卷的限制（见下文相应章节）。

## CSI 卷附加限制和集群自动扩缩器

当传入 --enable-csi-node-aware-scheduling=true 参数时，Cluster Autoscaler 可以将 CSI 卷限制纳入考量。此选项与 VolumeLimitScaling 特性门控相互独立。

如果你使用 Cluster Autoscaler，只有当 Cluster Autoscaler 配置了--enable-csi-node-aware-scheduling=true 时，才可以将 spec.preventPodSchedulingIfMissing 设置为 true。否则，其调度模拟不会包含新节点所需的 CSINode 信息，Cluster Autoscaler 可能无法为使用 CSI 卷的 Pending Pod 完成扩容。
