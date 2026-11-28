package com.horsecoder.skilllab.liutianyu;

import cc.eamon.open.flow.config.flow.FlowConfig;
import cc.eamon.open.flow.config.flow.FlowNodeConfig;
import cc.eamon.open.flow.config.flow.FlowRouteConfig;
import cc.eamon.open.flow.config.flow.node.FlowParamConfig;
import cc.eamon.open.flow.config.flow.node.FlowResultConfig;
import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.context.FlowContextHolder;
import cc.eamon.open.flow.core.context.Initializer;
import cc.eamon.open.flow.core.context.InitializerEnums;
import cc.eamon.open.flow.core.stereotype.Flow;
import cc.eamon.open.flow.core.stereotype.execute.holder.FlowHolder;
import cc.eamon.open.flow.core.stereotype.support.route.ExecutorHolder;
import cc.eamon.open.flow.remote.FlowRequest;
import cc.eamon.open.flow.spring.FlowComponent;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.horsecoder.common.whuTalent.core.flow.FlowEngineService;
import com.horsecoder.skilllab.liutianyu.SkillLabV2Workflow.Execution;
import com.horsecoder.skilllab.liutianyu.SkillLabV2Workflow.Node;
import com.horsecoder.skilllab.liutianyu.SkillLabV2Workflow.Plan;
import com.horsecoder.skilllab.liutianyu.SkillLabV2Workflow.Run;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@FlowComponent
public class SkillLabV2Engine {
    private static final String DISPATCH = "LIUTIANYU_V2_DISPATCH";
    private static final String DISABLED = "LIUTIANYU_V2_DISABLED";
    private static final String BEGIN = "LIUTIANYU_V2_BEGIN_WORKFLOW";
    private static final String PREPARE = "prepare-workflow";
    private static final String RUNTIME_SCOPE = "liutianyu-v2-workflow-runtime";
    private final Map<String, Integer> generations = new LinkedHashMap<>();
    private final Map<String, Plan> workflows = new LinkedHashMap<>();
    private final String session = UUID.randomUUID().toString();
    private final FlowEngineService flows;
    private final SkillLabV2Runner runner;
    private final ObjectMapper json;

    public SkillLabV2Engine(FlowEngineService flows, SkillLabV2Runner runner, ObjectMapper json) {
        this.flows = flows;
        this.runner = runner;
        this.json = json;
    }

    synchronized Map<String, Registration> registrations(Iterable<String> ids) {
        Map<String, Registration> states = new LinkedHashMap<>();
        for (String id : ids) {
            states.put(id, registration(id));
        }
        return states;
    }

    synchronized Registration change(String id, boolean enabled) throws Exception {
        // 首次使用时初始化课程应用装配的 Spring FlowComponent。
        FlowEngine.instance().release();
        install(atomicConfiguration(flowId(id), enabled ? DISPATCH : DISABLED));
        generations.merge(id, 1, Integer::sum);
        // rsi-flow 的子流程节点会缓存 FlowHolder。重新装配受影响的父流程以绑定本代 Skill。
        for (Map.Entry<String, Plan> entry : workflows.entrySet()) {
            if (entry.getValue().workflow.nodes.stream().anyMatch(node -> id.equals(node.skillId))) {
                install(compositeConfiguration(entry.getKey(), entry.getValue()));
            }
        }
        return registration(id);
    }

    synchronized FlowConfig register(Plan plan) throws Exception {
        FlowEngine.instance().release();
        String id = "@com.horsecoder.skilllab.liutianyu/workflow/" + plan.workflow.dataset + "/" + plan.workflow.caseId;
        requireLoaded(plan);
        FlowConfig config = compositeConfiguration(id, plan);
        install(config);
        workflows.put(id, plan);
        return config;
    }

    synchronized Run registerAndExecute(Plan plan) throws Exception {
        return execute(register(plan).getId());
    }

    synchronized Run execute(String id) throws Exception {
        Plan plan = workflow(id);
        requireLoaded(plan);
        FlowRequest request = new FlowRequest();
        request.setFlowId(id);
        request.setParams(Collections.emptyMap());
        try {
            Object result = flows.runFlowByFlowId(request).get("result");
            if (!(result instanceof String)) {
                throw new IllegalStateException("rsi-flow 未返回组合流程结果");
            }
            Run run = json.readValue((String) result, Run.class);
            if (!id.equals(run.flowId) || ("passed".equals(run.status) && run.nodes.size() != plan.workflow.nodes.size())) {
                throw new IllegalStateException("rsi-flow 未完整调度组合流程 " + id);
            }
            return run;
        } finally {
            FlowContextHolder.clear();
            ExecutorHolder.clear();
        }
    }

    private Plan workflow(String id) {
        Plan plan = workflows.get(id);
        if (plan == null) {
            throw new IllegalArgumentException("未知或未注册的组合流程 " + id);
        }
        return plan;
    }

    private void requireLoaded(Plan plan) {
        for (Node node : plan.workflow.nodes) {
            if (!registration(node.skillId).loaded) {
                throw new IllegalStateException("Skill 已撤销或尚未装配 " + node.skillId);
            }
        }
    }

    @Flow(BEGIN)
    public void begin(String workflowId) throws Exception {
        Plan plan = workflow(workflowId);
        requireLoaded(plan);
        FlowEngine flow = FlowEngine.instance();
        flow.register(RUNTIME_SCOPE, "execution", new Execution(workflowId, plan));
        for (Node node : plan.workflow.nodes) {
            flow.register(nodeScope(workflowId, node.id), "payload", node.id);
        }
    }

    @Flow(DISPATCH)
    public void dispatch(String payload) throws Exception {
        FlowEngine flow = FlowEngine.instance();
        Object state = flow.retrieve(RUNTIME_SCOPE, "execution");
        if (!(state instanceof Execution)) {
            throw new IllegalStateException("请从已注册的组合流程调度此节点");
        }
        Execution execution = (Execution) state;
        if (execution.finished()) {
            throw new IllegalStateException("原生路由在流程结束后仍调度节点 " + payload);
        }
        Node current = execution.plan.workflow.nodes.get(execution.run.nodes.size());
        execution.execute(payload, registration(current.skillId), runner);
        if (execution.finished()) {
            execution.save(json);
        }
        flow.register("result", json.writeValueAsString(execution.run));
        flow.register("proceed", "passed".equals(execution.run.status));
    }

    @Flow(DISABLED)
    public void disabled(String payload) {
        throw new IllegalStateException("Skill 已撤销");
    }

    private Registration registration(String id) {
        String flowId = flowId(id);
        FlowHolder holder = InitializerEnums.DEFAULT.getInitializer().getFlowHolder(flowId);
        boolean loaded = holder != null && DISPATCH.equals(holder.getFlowConfig().getNodes().get(0).getReference());
        return new Registration(loaded, generations.getOrDefault(id, 0), flowId, session);
    }

    private static String flowId(String id) {
        return "@com.horsecoder.skilllab.liutianyu/v2/" + id;
    }

    private void install(FlowConfig config) throws Exception {
        Initializer initializer = InitializerEnums.DEFAULT.getInitializer();
        String id = config.getId();
        FlowHolder holder = new FlowHolder(config);
        FlowHolder previous = initializer.getFlowHolder(id);
        initializer.addExtraFlowConfig(Collections.singletonMap(id, config));
        initializer.addExtraFlowHolder(Collections.singletonMap(id, holder));
        if (previous != null) {
            previous.getFlowConfig().getNodes().forEach(initializer.getFlowNodeConfigFlowConfigs()::remove);
        }
    }

    private FlowConfig atomicConfiguration(String id, String reference) {
        FlowNodeConfig dispatch = node("dispatch", "event", reference);
        dispatch.setParams(Collections.singletonList(parameter("payload", id)));
        dispatch.setResults(nodeResults());
        FlowConfig config = configuration(id);
        config.setParams(Collections.singletonList(parameter("payload", id)));
        config.setResults(nodeResults());
        config.setNodes(Collections.singletonList(dispatch));
        config.setRoutes(Arrays.asList(route("start", "dispatch", "true"), route("dispatch", "end", "true")));
        return config;
    }

    private FlowConfig compositeConfiguration(String id, Plan plan) {
        FlowConfig config = configuration(id);
        config.setTitle(plan.fixture.title);
        config.setResults(Collections.singletonList(result("result", "String")));

        FlowNodeConfig prepare = node(PREPARE, "event", BEGIN);
        FlowParamConfig key = parameter("workflowId", nodeScope(id, PREPARE));
        key.setNotnull(false);
        key.setDefaultValue(id);
        prepare.setParams(Collections.singletonList(key));
        List<FlowNodeConfig> nodes = new ArrayList<>();
        nodes.add(prepare);
        List<FlowRouteConfig> routes = new ArrayList<>();
        routes.add(route("start", PREPARE, "true"));
        String previous = PREPARE;
        for (Node step : plan.workflow.nodes) {
            FlowNodeConfig child = node(step.id, "flow", flowId(step.skillId));
            child.setParams(Collections.singletonList(parameter("payload", nodeScope(id, step.id))));
            child.setResults(nodeResults());
            nodes.add(child);
            if (PREPARE.equals(previous)) {
                routes.add(route(previous, step.id, "true"));
            } else {
                routes.add(route(previous, step.id, "proceed == true"));
                routes.add(route(previous, "end", "default"));
            }
            previous = step.id;
        }
        routes.add(route(previous, "end", "true"));
        config.setNodes(nodes);
        config.setRoutes(routes);
        return config;
    }

    private static String nodeScope(String workflowId, String nodeId) {
        return workflowId + "/bind/" + nodeId;
    }

    private FlowConfig configuration(String id) {
        FlowConfig config = new FlowConfig();
        config.setId(id);
        config.setName(id.substring(id.lastIndexOf('/') + 1));
        config.setType("flow");
        return config;
    }

    private FlowParamConfig parameter(String name, String scope) {
        FlowParamConfig param = new FlowParamConfig();
        param.setName(name);
        param.setScope(scope);
        param.setType("String");
        param.setNotnull(true);
        return param;
    }

    private List<FlowResultConfig> nodeResults() {
        return Arrays.asList(result("result", "String"), result("proceed", "Boolean"));
    }

    private FlowResultConfig result(String name, String type) {
        FlowResultConfig output = new FlowResultConfig();
        output.setName(name);
        output.setType(type);
        output.setNotnull(true);
        return output;
    }

    private FlowNodeConfig node(String id, String type, String reference) {
        FlowNodeConfig node = new FlowNodeConfig();
        node.setId(id);
        node.setType(type);
        node.setReference(reference);
        return node;
    }

    private FlowRouteConfig route(String from, String to, String condition) {
        FlowRouteConfig route = new FlowRouteConfig();
        route.setSource(from);
        route.setTarget(to);
        route.setCondition(condition);
        return route;
    }

    public static class Registration {
        public final boolean loaded;
        public final int generation;
        public final String flowId;
        public final String session;

        Registration(boolean loaded, int generation, String flowId, String session) {
            this.loaded = loaded;
            this.generation = generation;
            this.flowId = flowId;
            this.session = session;
        }
    }
}
