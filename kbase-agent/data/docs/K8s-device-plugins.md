# Kubernetes · 设备插件

Kubernetes 提供了一个设备插件框架，你可以用它来将系统硬件资源发布到 kubelet。

供应商可以实现设备插件，由你手动部署或作为 daemonset 来部署，而不必定制 Kubernetes 本身的代码。目标设备包括 GPU、高性能 NIC、FPGA、InfiniBand 适配器以及其他类似的、可能需要特定于供应商的初始化和设置的计算资源。

## 注册设备插件

成功注册后，设备插件就向 kubelet 发送它所管理的设备列表，然后 kubelet 负责将这些资源发布到 API 服务器，作为 kubelet 节点状态更新的一部分。

比如，设备插件在 kubelet 中注册了 hardware-vendor.example/foo 并报告了节点上的两个运行状况良好的设备后，节点状态将更新以通告该节点已安装 2 个"Foo" 设备并且是可用的。

## 设备插件的实现

插件并非必须为 GetPreferredAllocation() 或 PreStartContainer() 提供有用的实现逻辑，调用 GetDevicePluginOptions() 时所返回的 DevicePluginOptions 消息中应该设置一些标志，表明这些调用（如果有）是否可用。kubelet 在直接调用这些函数之前，总会调用 GetDevicePluginOptions() 来查看哪些可选的函数可用。

工作流程的顺序很重要。插件必须在向 kubelet 注册自己之前开始提供 gRPC 服务，才能保证注册成功。

设备管理器处理完全限定的 CDI 设备名称时，需要为 kubelet 和 kube-apiserver 启用 DevicePluginCDIDevices 特性门控。在 Kubernetes v1.28 版本中作为 Alpha 特性被加入，在 v1.29 版本中升级为 Beta 特性并在 v1.31 版本升级为稳定可用特性。

## 处理 kubelet 重启

设备插件应能监测到 kubelet 重启，并且向新的 kubelet 实例来重新注册自己。新的 kubelet 实例启动时会删除 /var/lib/kubelet/device-plugins （设备插件的硬编码路径）下所有已经存在的 UNIX 套接字。设备插件需要能够监控到它的 UNIX 套接字被删除，并且当发生此类事件时重新注册自己。

## 设备插件和不健康的设备

有时会发生设备出现故障或者被关闭的情况，这时，设备插件的职责是使用 ListAndWatch Response API 将相关情况通报给 kubelet。

一旦设备被标记为不健康，kubelet 将减少节点上此资源的可分配数量，以反映有多少设备可用于调度新的 Pod，资源的容量数量不会因此发生改变。

分配给故障设备的 Pod 将继续分配给该设备。通常情况下，依赖于设备的代码将开始失败，如果 Pod 的 restartPolicy 不是 Always，则 Pod 可能会进入 Failed 阶段，否则会进入崩溃循环。

在 Kubernetes v1.31 之前，要知道 Pod 是否与故障设备关联，可以使用 PodResources API。

当 ResourceHealthStatus 特性门控被启用（自 v1.36 起为 Beta 版并默认启用）时，allocatedResourcesStatus 字段将添加到每个容器状态中，位于每个 Pod 的 .status 内。allocatedResourcesStatus 字段报告分配给容器的每个设备的健康信息。每个资源健康状况条目都可以包含一个可选的“message”字段，其中包含有关健康状况的更多易于理解的上下文信息，如错误详情或故障原因。

对于发生故障的 Pod，或者你怀疑存在故障的情况，你可以使用此状态来了解 Pod 行为是否可能与设备故障有关。例如，如果加速器报告过热事件，则 allocatedResourcesStatus 字段能够报告此情况。

## 设备插件部署

你可以将你的设备插件作为节点操作系统的软件包来部署、作为 DaemonSet 来部署或者手动部署。

规范目录 /var/lib/kubelet/device-plugins（在 kubelet 中硬编码）是需要特权访问的，所以设备插件必须要在被授权的安全的上下文中运行。如果你将设备插件部署为 DaemonSet，/var/lib/kubelet/device-plugins 目录必须要在插件的 PodSpec 中声明作为 volume 被挂载到插件中。

如果你选择 DaemonSet 方法，你可以通过 Kubernetes 进行以下操作：将设备插件的 Pod 放置在节点上，在出现故障后重新启动守护进程 Pod，来进行自动升级。

## API 兼容性

之前版本控制方案要求设备插件的 API 版本与 kubelet 的版本完全匹配。自从此特性在 v1.12 中进阶为 Beta 后，这不再是硬性要求。API 是版本化的，并且自此特性进阶 Beta 后一直表现稳定。因此，kubelet 升级应该是无缝的，但在稳定之前 API 仍然可能会有变更，还不能保证升级不会中断。

若在需要升级到具有较新设备插件 API 版本的某个 Kubernetes 版本的节点上运行这些设备插件，请在升级这些节点之前先升级设备插件以支持这两个版本。采用该方法将确保升级期间设备分配的连续运行。

## 监控设备插件资源

为了监控设备插件提供的资源，监控代理程序需要能够发现节点上正在使用的设备，并获取元数据来描述哪个指标与容器相关联。设备监控代理暴露给 Prometheus 的指标应该遵循 Kubernetes Instrumentation Guidelines（英文），使用 pod、namespace 和 container 标签来标识容器。

## List gRPC 端点

这一 List 端点提供运行中 Pod 的资源信息，包括类似独占式分配的 CPU ID、设备插件所报告的设备 ID 以及这些设备分配所处的 NUMA 节点 ID。此外，对于基于 NUMA 的机器，它还会包含为容器保留的内存和大页的信息。

从 Kubernetes v1.27 开始，List 端点可以通过 DynamicResourceAllocation API 提供在 ResourceClaims 中分配的当前运行 Pod 的资源信息。从 Kubernetes v1.34 开始，此特性默认启用。

## GetAllocatableResources gRPC 端点

端点 GetAllocatableResources 提供工作节点上原始可用的资源信息。此端点所提供的信息比导出给 API 服务器的信息更丰富。

GetAllocatableResources 应该仅被用于评估一个节点上的可分配的资源。如果目标是评估空闲/未分配的资源，此调用应该与 List() 端点一起使用。除非暴露给 kubelet 的底层资源发生变化，否则 GetAllocatableResources 得到的结果将保持不变。这种情况很少发生，但当发生时（例如：热插拔，设备健康状况改变），客户端应该调用 GetAllocatableResources 端点。

然而，调用 GetAllocatableResources 端点在 CPU、内存被更新的情况下是不够的，kubelet 需要重新启动以获取正确的资源容量和可分配的资源。

ContainerDevices 会向外提供各个设备所隶属的 NUMA 单元这类拓扑信息。NUMA 单元通过一个整数 ID 来标识，其取值与设备插件所报告的一致。设备插件注册到 kubelet 时会报告这类信息。

gRPC 服务通过 kubelet 根目录（通常为 /var/lib/kubelet/pod-resources/kubelet.sock）下的 Unix 套接字 pod-resources/kubelet.sock 提供。设备插件资源的监控代理程序可以部署为守护进程或者 DaemonSet。位于 kubelet 根目录（通常为 /var/lib/kubelet/pod-resources）下的标准 pod-resources 目录需要特权访问权限。所以监控代理程序必须要在获得授权的安全的上下文中运行。如果设备监控代理以 DaemonSet 形式运行，必须要在插件的 PodSpec 中声明将 pod-resources 目录以卷的形式被挂载到设备监控代理中。

在从 DaemonSet 或以容器形式部署在主机上的任何其他应用中访问 pod-resources/kubelet.sock 时，如果将套接字作为卷挂载，最好的做法是挂载目录 pod-resources 而不是 socket 文件本身。这样可以确保在 kubelet 重新启动后，容器将能够重新连接到此套接字。

在典型的 Linux 节点上，这意味着挂载 /var/lib/kubelet/pod-resources/，而不是 /var/lib/kubelet/pod-resources/kubelet.sock。

容器挂载是通过引用套接字或目录的 inode 进行管理的，具体取决于挂载的内容。当 kubelet 重新启动时，套接字会被删除并创建一个新的套接字，而目录则保持不变。因此，针对原始套接字的 inode 将变得无法使用，而到目录的 inode 将继续正常工作。

## Get gRPC 端点

Get 端点提供了当前运行 Pod 的资源信息。它会暴露与 List 端点中所述类似的信息。Get 端点需要当前运行 Pod 的 PodName 和 PodNamespace。

Get 端点可以提供与动态资源分配 API 所分配的动态资源相关的 Pod 信息。从 Kubernetes v1.34 开始，此特性已默认启用。

## 设备插件与拓扑管理器的集成

拓扑管理器是 kubelet 的一个组件，它允许以拓扑对齐方式来调度资源。为了做到这一点，设备插件 API 进行了扩展来包括一个 TopologyInfo 结构体。

设备插件希望拓扑管理器可以将填充的 TopologyInfo 结构体作为设备注册的一部分以及设备 ID 和设备的运行状况发送回去。然后设备管理器将使用此信息来咨询拓扑管理器并做出资源分配决策。

TopologyInfo 支持将 nodes 字段设置为 nil 或一个 NUMA 节点的列表。这样就可以使设备插件通告跨越多个 NUMA 节点的设备。

将 TopologyInfo 设置为 nil 或为给定设备提供一个空的 NUMA 节点列表表示设备插件没有该设备的 NUMA 亲和偏好。
