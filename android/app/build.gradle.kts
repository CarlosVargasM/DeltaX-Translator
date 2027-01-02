import java.util.Base64
plugins { id("com.android.application") version "8.7.3"; id("org.jetbrains.kotlin.android") version "2.0.21" }
android {
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    namespace = "com.deltax.translator"; compileSdk = 35
defaultConfig { applicationId = "com.deltax.translator"; minSdk = 26; targetSdk = 35; versionCode = 11; versionName = "1.1.0" } }

dependencies { implementation("com.squareup.okhttp3:okhttp:4.12.0"); implementation("com.google.mlkit:translate:17.0.3"); implementation("com.microsoft.onnxruntime:onnxruntime-android:1.20.0"); testImplementation("junit:junit:4.13.2"); testImplementation("org.json:json:20240303") }

val generateBrandIcon by tasks.registering {
    val source = file("src/main/assets/deltax-icon.png.b64")
    val target = file("src/main/res/drawable/deltax_icon.png")
    inputs.file(source); outputs.file(target)
    doLast { target.parentFile.mkdirs(); target.writeBytes(Base64.getMimeDecoder().decode(source.readText())) }
}
tasks.named("preBuild") { dependsOn(generateBrandIcon) }
