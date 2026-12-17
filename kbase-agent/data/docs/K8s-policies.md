# Kubernetes · PodGroup 调度策略

每个 PodGroup 都必须在其 spec.schedulingPolicy 字段中声明一个调度策略。此策略决定了调度器如何处理组中的 Pod 集合。

## 策略类型

schedulingPolicy 字段支持两种策略类型：basic 和 gang。你必须指定其中一种。

## Basic 策略

basic 策略指示调度器尽力评估所有 Pod。与 gang 策略不同，使用 basic 策略的 PodGroup 无论其当前有多少 Pod 可调度，都被认为是可行的。

使用 basic 策略的主要原因是将 Pod 组织成组，以提升可观测性和管理能力，同时仍然在单个原子 PodGroup 调度周期内对它们进行一起评估。

此策略可用于那些不需要同时启动但逻辑上属于同一组的群体，或者为不涉及“全有或全无”的组约束提供扩展空间。

## Gang 策略

gang 策略强制执行“全有或全无”的调度机制。这对于紧密耦合的工作负载非常重要，因为部分启动可能导致死锁或资源浪费。

此策略常用于 Job 或其他需要所有 Worker 同时运行才能推进的批处理任务。

## 通过 PodGroupTemplates 设置策略

使用 Workload API 时，你需要在 PodGroupTemplates 中定义调度策略。工作负载控制器会将模板中的策略复制到它创建的每个 PodGroup 中，从而使 PodGroup 成为自包含的。对工作负载模板的更改只会影响新创建的 PodGroup，而不会影响已存在的 PodGroup。

对于独立 PodGroup（未通过工作负载创建），你可以直接在 PodGroup 本身上设置 spec.schedulingPolicy。

## CompositePodGroup 中的策略

当 CompositePodGroup 特性门控和 scheduling.k8s.io/v1alpha3 API 组启用时，Workload 中的 CompositePodGroupTemplate 和 CompositePodGroup 对象也可以声明调度策略。

PodGroup 中的调度策略管理的是一组单个 Pod，而 CompositePodGroup 的调度策略管理的是其直接的子组（可以是 CompositePodGroup 和 PodGroup 对象）。

## 通过模板设置复合策略

使用 Workload API 时，CompositePodGroup 的调度策略在 CompositePodGroupTemplate 中定义。工作负载控制器会将模板中指定的 schedulingPolicy 复制到运行时创建的每个 CompositePodGroup 中。与可以更新 minCount 的叶子 PodGroupTemplate 不同，CompositePodGroupTemplate 中的 minGroupCount 是不可变的。
