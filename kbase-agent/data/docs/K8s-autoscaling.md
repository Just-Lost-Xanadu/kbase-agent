# Kubernetes · 自动扩缩工作负载

在 Kubernetes 中，你可以根据当前的资源需求扩缩工作负载。这让你的集群可以更灵活、更高效地面对资源需求的变化。

当你扩缩工作负载时，你可以增加或减少工作负载所管理的副本数量，或者就地调整副本的可用资源。

## 自动扩缩工作负载

在 Kubernetes 中自动扩缩的概念是指自动更新管理一组 Pod 的能力（例如 Deployment）。

## 水平扩缩工作负载

在 Kubernetes 中，你可以使用 HorizontalPodAutoscaler（HPA）实现工作负载的自动水平扩缩。

它以 Kubernetes API 资源和控制器的方式实现，并定期调整工作负载中副本的数量以满足设置的资源利用率，如 CPU 或内存利用率。

这是一个为 Deployment 部署配置 HorizontalPodAutoscaler 的示例教程。

## 垂直扩缩工作负载

你可以使用 VerticalPodAutoscaler（VPA）实现工作负载的垂直扩缩。不同于 HPA，VPA 并非默认包含于 Kubernetes，而是一个附加组件，你或集群管理员可能需要在使用它之前部署该组件。

安装后，你可以为工作负载创建 CustomResourceDefinitions (CRD)，定义如何以及何时扩缩被管理副本的资源。

你需要在集群中安装 Metrics Server，这样，你的 VPA 才能正常工作。

## 根据集群规模自动扩缩

对于需要根据集群规模实现扩缩的工作负载（例如：cluster-dns 或者其他系统组件），你可以使用 Cluster Proportional Autoscaler。与 VPA 一样，这个项目不是 Kubernetes 核心项目的一部分，它在 GitHub 上有自己的项目。

集群弹性伸缩器（Cluster Proportional Autoscaler）会观测可调度节点和处理器核数量，并调整目标工作负载的副本数量。

如果副本的数量需要保持一致，你可以使用 Cluster Proportional Vertical Autoscaler 来根据集群规模进行垂直扩缩。这个项目目前处于 Beta 阶段，你可以在 GitHub 上找到它。

集群弹性伸缩器（Cluster Proportional Autoscaler）通过调整工作负载副本数量实现扩缩容，而垂直集群弹性伸缩器 (Cluster Proportional Vertical Autoscaler) 则根据集群中的节点数和/或 CPU 核数，调整工作负载（例如 Deployment 或 DaemonSet）的资源请求值。

## 事件驱动型自动扩缩

通过事件驱动实现工作负载的扩缩也是可行的，例如使用 Kubernetes Event Driven Autoscaler (KEDA)。

KEDA 是 CNCF 的毕业项目，能让你根据要处理事件的数量对工作负载进行扩缩，例如队列中消息的数量。有多种针对不同事件源的适配可供选择。

## 根据计划自动扩缩

与事件驱动自动扩缩容类似，这种行为可以使用 KEDA 和 Cron scaler 实现。Cron 扩缩器允许你根据预设的时间表（以及时区）对工作负载进行扩容或缩容。
