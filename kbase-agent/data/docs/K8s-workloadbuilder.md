# Kubernetes · 调度构建块 API 与 workloadbuilder 库

工作负载感知调度在 scheduling.k8s.io API 组下定义了一组可重用的 API 构建块。控制器作者可以将这些原语嵌入自己的 API，以便用户能够以一致的模式在整个生态系统中表达调度意图（Gang 调度、拓扑、干扰行为），而共享的 workloadbuilder 库则把这种意图编译为面向调度器的 Workload、PodGroup 和 CompositePodGroup 对象。

目前这些构建块的内置使用方是 Job 控制器，它由 WorkloadWithJob 特性门控控制启用。

## 可重用的构建块

这些构建块是 scheduling.k8s.io/v1alpha3 API 组中强类型的 Go 结构体。它们是面向控制器作者的：控制器将这些结构体作为字段嵌入自己的 API 类型，再由 workloadbuilder 库进行编译。类型名称遵循两种约定：叶子级类型的名称以 WorkloadPodGroup... 为前缀（例如 WorkloadPodGroupSchedulingPolicy），多级变体则以 WorkloadCompositePodGroup... 为前缀。

每个控制器都可以为自己的 API 选择惯用的字段名称和结构，因此这些构建块并不强制固定的顶层结构。虽然并非硬性要求，但建议复用标准的字段名称和结构，这样在一个控制器的资源上配置过 Gang 调度的用户，就能在另一个控制器的资源上认出相同的选项。

另一个控制器可能会按照多组件工作负载的各个组件来嵌套相同的构建块，也可能只支持其中的一部分。

## 调度策略

调度策略构建块所包含的 basic 和 gang 策略与 PodGroup 的 spec.schedulingPolicy 相同。关于每种策略的含义以及调度器如何应用它们，参见 PodGroup 调度策略。

唯一的区别是该构建块中 gang 的最小数量是可选的。用户可以保持 minCount 未设置，此时控制器会提供一个适合自身领域的默认值；例如，Job 控制器使用 Job 的并行度。

## 调度约束

调度约束构建块所包含的是拓扑感知工作负载调度中所述的拓扑约束：一个用于指定域（例如机架或可用区）的节点标签键，组内每个 Pod 都必须共享该域；每个组最多只能有一个拓扑约束。控制器应在创建后冻结该字段，因为在编译后的 Workload 中约束是不可变的。

## 干扰模式

干扰模式构建块用于选择组内的 Pod 是可以被逐个干扰（single），还是只能作为一个整体被干扰（all）；这与 Pod 组干扰和优先级中所述的 Pod 和 PodGroup 两种干扰模式相对应。

该库会拒绝没有意义的组合。例如，对于使用 BasicSchedulingPolicy 的 PodGroup，应阻止其使用 all 干扰模式，因为抢占单元不能大于调度单元 ——以逐 Pod 方式调度的组没有组级别的单元可供抢占或干扰。

## 资源申领

资源申领构建块用于表达哪些动态资源分配申领由组内每个 Pod 共享，而不是按 Pod 分别分配。每个条目都在组内为该申领命名，并指向一个现有的 ResourceClaim 或 ResourceClaimTemplate，申领由后者生成。一个组最多可以声明四个申领。

Pod 通过在自己的规约中声明一个匹配的申领来使用分配给该组的设备，使用相同的名称并引用同一个对象。

## 复合构建块

编排其他控制器的多级控制器（例如用 JobSet 创建 Job）需要协调组之组。针对这一层，API 提供了一组类似的原语，名称以 WorkloadCompositePodGroup... 为前缀（例如 WorkloadCompositePodGroupSchedulingPolicy）。它们的形态与叶子级构建块相同，只是复合的 gang 策略使用 minGroupCount（必须能够一起调度的最小子组数）来代替叶子级的 minCount。将叶子类型和复合类型区分开来，可以让每个层级独立演进。

## 示例：Job 集成

Job 控制器是这些构建块的内置使用示例。用户填写 Job 的 spec.scheduling，控制器会将其编译为 Workload 和 PodGroup。关于完整的 Job 清单、省略 spec.scheduling 时适用的默认值，以及创建后可更改哪些字段，参见与 Workload API 集成。

## workloadbuilder 库

workloadbuilder 是一个共享的 Go 库，它把控制器的调度意图转换为面向调度器的 Workload 及其运行时的 PodGroup/CompositePodGroup 对象，这样每个控制器都不必重新实现默认值填充、验证和模板编译。它同时面向树内控制器（例如 Job 控制器）和树外控制器（例如 JobSet 或 Kubeflow TrainJob），后者像引入其他任何 Go 依赖一样将它像供应商一样加进来。该库位于 k8s.io/component-helpers/scheduling/schedulingv1/workloadbuilder。

该库使用 scheduling.k8s.io/v1alpha3 的构建块，将它们编译为 scheduling.k8s.io/v1beta1 的 Workload 和 PodGroup 对象，而 CompositePodGroup 对象仍为 scheduling.k8s.io/v1alpha3。

## 控制器如何使用该库

关于此流程完整、可运行的版本（包括 Job 控制器如何将其串联起来），请参见包参考中的示例。

## 验证调度配置

验证在创建对象和更新对象时也有所不同。更新时，该库还会额外强制检查创建后被冻结的字段，这意味着控制器必须同时提供之前存储的配置和新配置。创建时没有可比较的对象，因此这些检查不适用。

## 选择启用调度选项

由于构建块类型由各个控制器共享，未来的发行版本可能会添加对某些控制器并不适用的调度选项。为防止新选项悄无声息地渗入，workloadbuilder 采用允许列表模型：控制器声明其支持的策略和干扰模式，Validate 会拒绝该集合之外的任何内容，并在违规构建块的字段路径处报告错误。

因此，选项默认被拒绝。引入新策略时，现有控制器会一直拒绝它，直到其维护者扩展允许列表为止；对树外控制器而言，这还意味着要一并更新其 vendor 的库副本。

## 从现有 Workload 生成 PodGroup

当 Workload 已经存在时（无论它是由父控制器编译而来，还是手工创建的），只管理运行时 PodGroup 的子控制器应改用 NewBuilderFromExistingWorkload。该构建器使用自己的属主引用，从提供的 Workload 创建 PodGroup 对象。它不进行任何验证或编译，因此现有的 Workload 永远不会被重新编译。
