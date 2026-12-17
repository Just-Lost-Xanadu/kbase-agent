# Kubernetes · 卷填充器（Populator）与数据源

本文描述了 Kubernetes 中的卷填充器和数据源。建议先了解持久卷（Persistent Volume）的相关内容。

当你创建一个 PersistentVolumeClaim 时，Kubernetes 为它配置的卷通常是空的。利用数据源，你可以请求在新卷中预先填充现有数据。卷填充器是根据 PersistentVolumeClaim 引用的数据源执行填充操作的控制器。

Kubernetes 内置支持数据源，可用于克隆现有卷或恢复卷快照。自定义卷填充器扩展了这一机制。数据源是一种自定义资源，即类型由 CustomResourceDefinition 定义的对象。填充器控制器会监视引用此类资源的 PersistentVolumeClaim，并从中填充新卷。

## 卷填充器和数据源

Kubernetes 支持自定义卷填充器。要使用自定义卷填充器，你必须为 kube-apiserver 和 kube-controller-manager 启用 AnyVolumeDataSource 特性门控。

卷填充器利用 PVC 规约中的 dataSourceRef 字段。与 dataSource 字段（只能包含对另一个 PersistentVolumeClaim 或 VolumeSnapshot 的引用）不同，dataSourceRef 字段可以包含对同一命名空间中任何对象的引用，除了 PVC 之外的核心对象。对于启用了特性门控的集群，建议使用 dataSourceRef 而不是 dataSource。

## 数据源引用

dataSourceRef 字段的行为几乎与 dataSource 字段相同。如果指定了其中一个而未指定另一个，API 服务器会为两个字段赋予相同的值。两个字段在创建后都不能更改，尝试为两个字段指定不同的值将导致验证错误。因此，这两个字段的内容始终相同。

用户应该在启用了特性门控的集群上始终使用 dataSourceRef，在未启用的集群上回退到 dataSource。在任何情况下都无需查看两个字段。语义略有不同的重复值仅为向后兼容而存在。特别是，旧版和新版控制器可以互操作，因为字段相同。

## 使用卷填充器

由于卷填充器是外部组件，如果未安装所有正确的组件，尝试创建使用卷填充器的 PVC 可能会失败。外部控制器应该在 PVC 上生成事件，以提供创建状态的反馈，包括由于缺少某些组件而无法创建 PVC 时的警告。

你可以将 Alpha 版本的卷数据源验证器控制器安装到你的集群中。当没有注册填充器来处理某种类型的数据源时，该控制器会在 PVC 上生成警告事件。当为 PVC 安装了合适的填充器时，填充器控制器负责报告与卷创建和过程中出现的问题相关的事件。

## 跨命名空间数据源

Kubernetes 支持跨命名空间卷数据源。要使用跨命名空间卷数据源，你必须为 kube-apiserver 和 kube-controller-manager 启用 AnyVolumeDataSource 和 CrossNamespaceVolumeDataSource 特性门控。此外，你还必须为 csi-provisioner 启用 CrossNamespaceVolumeDataSource 特性门控。

启用 CrossNamespaceVolumeDataSource 特性门控允许你在 dataSourceRef 字段中指定命名空间。
