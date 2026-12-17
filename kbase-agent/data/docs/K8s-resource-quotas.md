# Kubernetes · 资源配额

当多个用户或团队共享具有固定节点数目的集群时，人们会担心有人使用超过其基于公平原则所分配到的资源量。

资源配额，由 ResourceQuota 对象定义，提供了限制每个命名空间的资源总消耗的约束。资源配额还可以限制在命名空间中可以创建的对象数量（按 API 类型计算），以及该命名空间中存在的 API 对象可能消耗的基础设施资源的总量。

## Kubernetes ResourceQuota 的工作原理

在集群容量小于各命名空间配额总和的情况下，可能存在资源竞争。资源竞争时，Kubernetes 系统会遵循先到先得的原则。

## 启用资源配额

ResourceQuota 的支持在很多 Kubernetes 版本中是默认启用的。当 API 服务器的命令行标志 --enable-admission-plugins= 中包含 ResourceQuota 时，资源配额会被启用。

当命名空间中存在一个 ResourceQuota 对象时，对于该命名空间而言，资源配额就是开启的。

## 资源配额的类型

ResourceQuota 机制允许你执行不同类别的限制。本节说明你可以执行的限制类型。

## 扩展资源的配额

由于扩展资源不可超量分配，因此没有必要在配额中为同一扩展资源同时指定 requests 和 limits。对于扩展资源而言，仅允许使用前缀为 requests. 的配额项。

## 本地临时存储的配额

如果所使用的是 CRI 容器运行时，容器日志会被计入临时存储配额，这可能会导致存储配额耗尽的 Pod 被意外地驱逐出节点。

## 对象数量的配额

例如，PodTemplate API 属于核心 API 组，因此如果你想限制某个命名空间中的 PodTemplate 对象的数量，你可以使用 count/podtemplates。

如果你以这种方式定义配额，它将应用于属于 API 服务器一部分的 Kubernetes API，以及 CustomResourceDefinition 支持的任何自定义资源。例如，要在 example.com API 组中创建 widgets 定制资源的配额，可以使用 count/widgets.example.com。如果你使用聚合 API 添加未定义为 CustomResourceDefinitions 的其他自定义 API，则核心 Kubernetes 控制平面不会对聚合 API 实施配额管理。如果合适，扩展 API 服务器需要为自定义 API 提供配额管理。

## 特殊语法

例如，pods 配额统计某个命名空间中所创建的、非终止状态的 pods 个数并确保其不超过某上限值。用户可能希望在某命名空间中设置 pods 配额，以避免有用户创建很多小的 Pod，从而耗尽集群所能提供的 Pod IP 地址。

## 配额和集群容量

ResourceQuota 与集群资源总量是完全独立的。它们通过绝对的单位来配置。所以，为集群添加节点时，资源配额不会自动赋予每个命名空间消耗更多资源的能力。

这些策略可以通过将资源配额作为一个组成模块、手动编写一个控制器来监控资源使用情况，并结合其他信号调整命名空间上的硬性资源配额来实现。

注意：资源配额对集群资源总体进行划分，但它对节点没有限制：来自不同命名空间的 Pod 可能在同一节点上运行。

## 配额作用域

每个配额都有一组相关的 scope（作用域），配额只会对作用域内的资源生效。配额机制仅统计所列举的作用域的交集中的资源用量。

当一个作用域被添加到配额中后，它会对作用域相关的资源数量作限制。如配额中指定了允许（作用域）集合之外的资源，会导致验证错误。

如果 operator 为 Exists 或 DoesNotExist，则不可以设置 values 字段。

## BestEffort Pod 作用域

此作用域仅跟踪 Pod 所消耗的配额。它只匹配具有 BestEffort QoS 类的 Pod。

## 非 BestEffort Pod 作用域

此作用域仅跟踪 Pod 所消耗的配额。它只匹配具有 Guaranteed 或 Burstable QoS 类的 Pod。

## 非终止中 Pod 作用域

此作用域仅跟踪非终止中 Pod 所消耗的配额。scopeSelector 的 operator 必须是 Exists。

如果 Pod 的 .spec.activeDeadlineSeconds 字段未设置，则该 Pod 处于非终止中状态。

## 终止中 Pod 作用域

此作用域仅跟踪终止中 Pod 所消耗的配额。scopeSelector 的 operator 必须是 Exists。

如果 Pod 的 .spec.activeDeadlineSeconds 字段被设置为任何数字，则该 Pod 被视为终止中。

## 跨名字空间的 Pod 亲和性作用域

你可以使用 CrossNamespacePodAffinity 配额作用域来限制哪些名字空间允许带有跨名字空间亲和性条件的 Pod 存在。更为具体一点，此作用域控制哪些 Pod 可以在 Pod（反）亲和性条件中设置 namespaces 或 namespaceSelector 字段。

禁止用户使用跨名字空间的亲和性条件可能是一种被期望的能力，因为带有反亲和性约束的 Pod 可能会阻止所有其他名字空间的 Pod 被调度到某失效域中。

## PriorityClass 作用域

带有 PriorityClass 作用域的 ResourceQuota 只会匹配具有特定优先级类的 Pod，并且仅在配额规约中的 scopeSelector 选择到某个特定 Pod 时才生效。

Pod 可以创建为特定的优先级。通过使用配额规约中的 scopeSelector 字段，你可以根据 Pod 的优先级控制其系统资源消耗。

## 示例

确认 "high" 优先级配额 pods-high 的 "Used" 统计信息已更改，并且其他两个配额未更改。

## 默认情况下限制 PriorityClass 的消耗

有时候可能希望当且仅当某名字空间中存在匹配的配额对象时，才可以创建特定优先级（例如 "cluster-services"）的 Pod。

通过这种机制，操作人员能够限制某些高优先级类仅出现在有限数量的命名空间中，而并非每个命名空间默认情况下都能够使用这些优先级类。

如果 Pod 的 priorityClassName 设置为 cluster-services，但要被创建到 kube-system 之外的别的名字空间，则 Pod 创建请求也被拒绝。

## VolumeAttributesClass 作用域

PersistentVolumeClaim（PVC）可以在创建时指定一个特定的 VolumeAttributesClass，并且在创建后也可以进行修改。你可以通过在配额规约中使用 scopeSelector 字段，基于关联的 VolumeAttributesClass 来控制 PVC 对存储资源的消耗。

仅当 ResourceQuota 的 scopeSelector 选择该 PVC 时，相关的 ResourceQuota 才会被匹配并计入消耗。
