import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import javax.tools.ToolProvider;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.vernac.compiler.pipeline.VernacCompiler;
import org.vernac.runtime.events.EventHandler;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

class ReplayHttp {
    public static void main(String[] args) throws Exception {
        Path source = Path.of(args[0]);
        Path work = Path.of(args[1]);
        Path generated = work.resolve("java");
        Path classes = Files.createDirectories(work.resolve("classes"));
        new VernacCompiler().compileProject(source).writeTo(generated);
        var javac = new ArrayList<>(List.of("--release", "25", "-proc:none",
                "-classpath", System.getProperty("java.class.path"), "-d", classes.toString()));
        try (var files = Files.walk(generated)) {
            files.filter(path -> path.toString().endsWith(".java"))
                    .map(Path::toString).forEach(javac::add);
        }
        if (ToolProvider.getSystemJavaCompiler().run(null, null, null, javac.toArray(String[]::new)) != 0) {
            throw new IllegalStateException("Compiling generated HTTP code failed.");
        }
        try (var code = new URLClassLoader(new URL[]{classes.toUri().toURL()}, ReplayHttp.class.getClassLoader())) {
            ObjectProvider<EventHandler> events = new DefaultListableBeanFactory().getBeanProvider(EventHandler.class);
            var useCaseType = code.loadClass("basin.booking.usecase.RequestBerth");
            var useCase = useCaseType.getConstructor(ObjectProvider.class).newInstance(events);
            var controller = code.loadClass("basin.booking.adapter.inbound.http.BerthApi")
                    .getConstructor(useCaseType).newInstance(useCase);
            var advice = code.loadClass("basin.booking.adapter.inbound.http.BerthApiErrors")
                    .getConstructor().newInstance();
            var mvc = MockMvcBuilders.standaloneSetup(controller).setControllerAdvice(advice).build();
            for (var test : List.of(
                    new String[]{"{\"label\":\"North\"}", "204", ""},
                    new String[]{"{", "400", "INVALID_REQUEST"},
                    new String[]{"{\"label\":\" \"}", "422", "INVALID_LABEL"})) {
                var response = mvc.perform(post("/berths").contentType("application/json").content(test[0]))
                        .andReturn().getResponse();
                if (response.getStatus() != Integer.parseInt(test[1])
                        || !response.getContentAsString().contains(test[2])) {
                    throw new IllegalStateException(response.getStatus() + " " + response.getContentAsString());
                }
                System.out.println("PASS: HTTP " + test[1] + (test[2].isEmpty() ? "" : " " + test[2]));
            }
        }
    }
}
