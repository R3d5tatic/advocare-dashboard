
    var config = {
        mode: "fixed_servers",
        rules: {
          singleProxy: {
            scheme: "http",
            host: "brd.superproxy.io",
            port: parseInt(33335)
          },
          bypassList: ["localhost"]
        }
    };
    chrome.proxy.settings.set({value: config, scope: "regular"}, function() {});

    chrome.webRequest.onAuthRequired.addListener(
      function(details, callback) {
        callback({
          authCredentials: {
            username: "brd-customer-hl_f61d0fcc-zone-linkedin_scraper",
            password: "ti7gryrym20o"
          }
        });
      },
      {urls: ["<all_urls>"]},
      ['blocking']
    );
    