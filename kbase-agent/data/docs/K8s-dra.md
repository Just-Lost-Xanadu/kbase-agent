# Kubernetes · 集群管理员使用动态资源分配的良好实践

本文介绍在利用动态资源分配（DRA）配置 Kubernetes 集群时的良好实践。这些指示说明适用于集群管理员。

## 分离 DRA 相关 API 的权限

DRA 是通过多个不同的 API 进行编排的。使用鉴权工具（如 RBAC 或其他方案）根据用户的角色来控制对相关 API 的访问权限。

通常情况下，DeviceClass 和 ResourceSlice 应仅限管理员和 DRA 驱动访问。通过申领机制来部署 Pod 的集群运维人员将需要访问 ResourceClaim API 和 ResourceClaimTemplate API。这两个 API 的作用范围都是命名空间。

## 部署与维护 DRA 驱动

DRA 驱动是运行在集群的每个节点上的第三方应用，对接节点的硬件和 Kubernetes 原生的 DRA 组件。安装方式取决于你所选的驱动，但通常会作为 DaemonSet 部署到集群中所有或部分节点上（可使用节点选择算符或类似机制）。

## 使用支持无缝升级的驱动（如可用）

DRA 驱动实现 kubeletplugin 包接口。你的驱动可能通过实现此接口的一个属性，支持两个版本共存一段时间，从而实现无缝升级。该功能仅适用于 kubelet v1.33 及更高版本，对于运行旧版 Kubernetes 的节点所组成的异构集群，可能不支持这种功能。请查阅你的驱动文档予以确认。

如果你的环境支持无缝升级，建议使用此功能以最大限度地减少驱动升级期间的调度延迟。

## 确认你的 DRA 驱动暴露了存活探针并加以利用

你的 DRA 驱动可能已实现用于健康检查的 gRPC 套接字，这是 DRA 驱动的良好实践之一。最简单的利用方式是将该 grpc 套接字配置为部署 DRA 驱动 DaemonSet 的存活探针。驱动文档或部署工具可能已包括此项配置，但如果你是自行配置或未以 Kubernetes Pod 方式运行 DRA 驱动，确保你的编排工具在该 grpc 套接字健康检查失败时能重启驱动。这样可以最大程度地减少 DRA 驱动的意外停机，并提升其自我修复能力，从而减少调度延迟或排障时间。

## 腾空节点时尽可能最后再腾空 DRA 驱动

DRA 驱动负责取消为 Pod 分配的任意设备的就绪状态。如果在具有申领的 Pod 被删除之前 DRA 驱动就被腾空，它将无法完成清理流程。如果你实现了自定义的节点腾空逻辑，建议在终止 DRA 驱动之前检查是否存在已分配/已保留的 ResourceClaim 或 ResourceClaimTemplate。

## 在大规模环境中在高负载场景下监控和调优组件

控制面组件 kube scheduler 以及 kube controller manager 中的内部 ResourceClaim 控制器在调度使用 DRA 申领的 Pod 时承担了大量任务。与不使用 DRA 的 Pod 相比，这些组件所需的 API 服务器调用次数、内存和 CPU 使用率都更高。此外，节点本地组件（如 DRA 驱动和 kubelet）也在创建 Pod 沙箱时使用 DRA API 分配硬件请求资源。尤其在集群节点数量众多或大量工作负载依赖 DRA 定义的资源申领时，集群管理员应当预先为相关组件配置合理参数以应对增加的负载。

组件配置不当可能会直接或连锁地影响 Pod 生命周期中的多个环节。例如，如果 kube-scheduler 组件的 QPS 和 Burst 配置值过低，调度器可能能快速识别适合的节点，但绑定 Pod 到节点的过程则会变慢。在使用 DRA 的调度流程中，kube-controller-manager 中 client-go 的 QPS 和 Burst 参数尤为关键。

## kube-controller-manager 指标

如果你观察到工作队列添加速率低、工作队列深度高和/或工作队列处理时间长，则说明控制器性能可能不理想。你可以考虑调优 QPS、Burst 以及 CPU/内存配置。

如果你观察到工作队列添加速率高、工作队列深度高，但工作队列处理时间合理，则说明控制器正在有效处理任务，但并发可能不足。由于控制器并发是硬编码的，所以集群管理员可以通过降低 Pod 创建 QPS 来减缓资源申领任务队列的压力。

## kube-scheduler 指标

以下调度器指标是所有 Pod 的整体性能聚合指标，不仅限于使用 DRA 的 Pod。需注意，这些端到端指标最终也会受到 kube-controller-manager 创建 ResourceClaim 的性能影响，尤其在广泛使用 ResourceClaimTemplate 的部署中。

## kubelet 指标

当绑定到节点的 Pod 必须满足 ResourceClaim 时，kubelet 会调用 DRA 驱动的 NodePrepareResources 和 NodeUnprepareResources 方法。你可以通过以下指标从 kubelet 的角度观察其行为。
