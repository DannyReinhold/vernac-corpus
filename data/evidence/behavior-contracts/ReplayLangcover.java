import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.vernac.runtime.events.EventHandler;
import org.vernac.runtime.ports.PatchField;
import tools.jackson.databind.json.JsonMapper;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

class ReplayLangcover {
    static void require(boolean passed, String label) {
        if (!passed) throw new AssertionError(label);
        System.out.println("PASS: " + label);
    }

    static void patch(String id, String namespace, String adapter) throws Exception {
        var prefix = namespace + ".adapter.outbound.";
        var dto = Class.forName(prefix + "dto." + adapter + "Dtos$Update");
        var mapping = Class.forName(prefix + "mapping." + adapter + "Mappings").getMethod("summarize", dto);
        var length = mapping.getReturnType().getMethod("length");
        var json = JsonMapper.builder().build();
        var set = mapping.invoke(null, json.readValue("{\"text\":\"seal\"}", dto));
        var clear = mapping.invoke(null, json.readValue("{\"text\":null}", dto));
        var unchanged = mapping.invoke(null, json.readValue("{}", dto));
        require(((PatchField<?>) length.invoke(set)).value().orElseThrow().equals(4), id + ".set");
        require(((PatchField<?>) length.invoke(clear)).isClear()
                && json.readTree(json.writeValueAsString(clear)).get("length").isNull(), id + ".clear");
        require(((PatchField<?>) length.invoke(unchanged)).isUnchanged()
                && !json.readTree(json.writeValueAsString(unchanged)).has("length"), id + ".unchanged");
    }

    static void http(String id, String namespace, String adapter, String base,
                     String usecase, String field) throws Exception {
        var prefix = namespace + ".adapter.inbound.http." + adapter;
        var usecaseType = Class.forName(namespace + ".usecase." + usecase);
        var beans = new DefaultListableBeanFactory();
        var usecaseValue = usecaseType.getConstructor(ObjectProvider.class)
                .newInstance(beans.getBeanProvider(EventHandler.class));
        var mvc = MockMvcBuilders.standaloneSetup(
                Class.forName(prefix).getConstructor(usecaseType).newInstance(usecaseValue))
                .setControllerAdvice(Class.forName(prefix + "Errors").getConstructor().newInstance()).build();
        var payload = "{\"" + field + "\":\"Trial\"}";
        var ok = mvc.perform(post(base).contentType("application/json").content(payload))
                .andReturn().getResponse();
        var tree = JsonMapper.builder().build().readTree(ok.getContentAsString());
        UUID.fromString(tree.path("id").asString());
        require(ok.getStatus() == 201 && "Trial".equals(tree.path(field).asString()), id + ".created");
        var malformed = mvc.perform(post(base).contentType("application/json").content("{"))
                .andReturn().getResponse();
        require(malformed.getStatus() == 400, id + ".malformed");
    }

    public static void main(String[] args) throws Exception {
        switch (args[0]) {
            case "patch" -> patch(args[1], args[2], args[3]);
            case "http" -> http(args[1], args[2], args[3], args[4], args[5], args[6]);
            default -> throw new IllegalArgumentException(args[0]);
        }
    }
}
