import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.vernac.compiler.application.ApplicationBindings;
import org.vernac.compiler.application.ApplicationDefinition;
import org.vernac.compiler.modules.ModuleContracts;
import org.vernac.compiler.modules.ModuleDefinition;
import org.vernac.compiler.modules.ModuleDescriptor;
import org.vernac.compiler.persistence.SchemaModel;
import org.vernac.compiler.pipeline.VernacCompiler;

class ReplayModule {
    public static void main(String[] args) throws Exception {
        Path fixture = Path.of(args[0]);
        var compiler = new VernacCompiler();
        var contract = publish(compiler, fixture.resolve("contract"), List.of());
        var provider = publish(compiler, fixture.resolve("provider"), List.of(contract));
        var dependencies = List.of(contract, provider);
        Path app = fixture.resolve("application");
        var resolved = compiler.analyzeProject(app.resolve("src/main/vernac"), dependencies);
        var code = compiler.generate(resolved, SchemaModel.empty(), Map.of());
        if (code.generatedFiles().stream().anyMatch(file -> file.packageName().startsWith("icefield.contract."))) {
            throw new IllegalStateException("Consumer regenerated producer classes.");
        }
        Path manifest = app.resolve("vernac-application.vapplication");
        var bindings = ApplicationBindings.generate(
                ApplicationDefinition.parse(manifest, Files.readString(manifest)),
                resolved, dependencies, code.generatedFiles(), false);
        var generated = bindings.files().toString();
        if (!generated.contains("icefield.reading-source") || !generated.contains("FixtureSource")) {
            throw new IllegalStateException("Expected provider binding in generated composition.");
        }
        System.out.println("PASS: module descriptors published, imported value reused, configured provider binding generated.");
    }

    private static ModuleDescriptor publish(VernacCompiler compiler, Path module,
                                            List<ModuleDescriptor> dependencies) throws Exception {
        Path manifest = module.resolve("vernac-module.vmodule");
        var resolved = compiler.analyzeProject(module.resolve("src/main/vernac"), dependencies);
        var generated = compiler.generate(resolved, SchemaModel.empty(), Map.of());
        return ModuleContracts.publish(ModuleDefinition.parse(manifest, Files.readString(manifest)),
                resolved, generated.generatedFiles(), "example.icefield", module.getFileName().toString(),
                "1.0.0", dependencies);
    }
}
