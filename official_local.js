var Selector = Java.type("java.net.ProxySelector");
var original = Selector.getDefault();
var direct = Java.type("java.util.Collections").singletonList(Java.type("java.net.Proxy").NO_PROXY);
var LocalHub = Java.extend(Selector, {
    select: function(uri) {
        if (String(uri.getHost()) === "127.0.0.1" && uri.getPort() === 10996) {
            return direct;
        }
        return original.select(uri);
    },
    connectFailed: function(uri, address, error) {
        original.connectFailed(uri, address, error);
    }
});
Selector.setDefault(new LocalHub());
Java.type("OpenBCI_GUI").main(Java.to([], "java.lang.String[]"));
