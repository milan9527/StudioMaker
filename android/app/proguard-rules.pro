# API models are (de)serialized with kotlinx.serialization; keep them and their generated serializers intact.
-keep class com.studiomaker.app.data.** { *; }
-keepclassmembers class com.studiomaker.app.data.** { *** Companion; kotlinx.serialization.KSerializer serializer(...); }
-keepattributes *Annotation*, InnerClasses, Signature
# AppAuth restores AuthState from JSON
-keep class net.openid.appauth.** { *; }
